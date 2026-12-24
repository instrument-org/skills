#!/usr/bin/env python3
"""Read text aloud into an audio file using Kokoro.

Writes WAV or MP3, by the output file's extension. The voice sets the
language: American, British, Spanish, French, Hindi, Italian or Brazilian
Portuguese. A blank line in the text becomes a longer pause.

Kokoro reads what is written, so spell out dates, times, addresses and
abbreviations first. The script warns about the ones it finds.

Runs on the CPU, faster than the speech it makes: about 5 times on Apple
silicon, 4 on a desktop Intel PC and 2.5 on a 2018 Intel laptop.

First run downloads the model and its voices (~355 MB, or ~120 MB with
--model small).
"""

import argparse
import hashlib
import os
import re
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# ONNX Runtime sends usage data to Microsoft by default, and reads this once,
# when it is first imported.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
DIGESTS = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
MODELS = {"large": "kokoro-v1.0.onnx", "small": "kokoro-v1.0.int8.onnx"}
RATE = 24000
PARAGRAPH_PAUSE = 0.6

# The first letter of a voice is its language, the second f or m. The model
# also has Japanese and Mandarin voices, which need a different phonemizer
# than the one kokoro-onnx brings.
LANGUAGES = {
    "a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr",
    "h": "hi", "i": "it", "p": "pt-br",
}
VOICES = """
af_alloy af_aoede af_bella af_heart af_jessica af_kore af_nicole af_nova
af_river af_sarah af_sky am_adam am_echo am_eric am_fenrir am_liam am_michael
am_onyx am_puck am_santa bf_alice bf_emma bf_isabella bf_lily bm_daniel
bm_fable bm_george bm_lewis ef_dora em_alex em_santa ff_siwis hf_alpha hf_beta
hm_omega hm_psi if_sara im_nicola pf_dora pm_alex pm_santa
""".split()

MISREAD = [
    ("email or web address", re.compile(
        r"https?://\S+|\S+@\S+\.\w+|\b\w[\w-]*\.(?:com|org|net|io|co|gov|edu)\b")),
    ("abbreviation with a period", re.compile(
        r"\b(?:[ap]\.m\.|(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\.)", re.I)),
    ("Markdown", re.compile(r"^#+ .*|\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|^\|.*", re.M)),
]


def misread_parts(text):
    """Finds the text Kokoro pauses oddly over or reads as symbols."""
    return [(kind, match.group()) for kind, pattern in MISREAD
            for match in pattern.finditer(text)]


def paragraphs(text):
    return [" ".join(part.split()) for part in re.split(r"\n\s*\n", text) if part.strip()]


def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "kokoro-onnx"


def model_file(name):
    """Returns the cached file, downloading it when it is not there yet."""
    path = cache_dir() / name
    if path.exists():
        return str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {name}", file=sys.stderr)
    # Its own temporary file, so an interrupted or parallel download never
    # leaves a partial model under the cached name.
    handle, partial = tempfile.mkstemp(dir=path.parent, prefix=name)
    try:
        with os.fdopen(handle, "wb") as output, urllib.request.urlopen(RELEASE + name, timeout=60) as response:
            shutil.copyfileobj(response, output)
        with open(partial, "rb") as downloaded:
            digest = hashlib.file_digest(downloaded, "sha256").hexdigest()
        if digest != DIGESTS[name]:
            sys.exit(f"The download of {name} was incomplete or changed. Run again.")
        os.replace(partial, path)
    finally:
        if os.path.exists(partial):
            os.remove(partial)
    return str(path)


def load_model(size="large"):
    from kokoro_onnx import Kokoro

    return Kokoro(model_file(MODELS[size]), model_file("voices-v1.0.bin"))


def speak(model, text, voice="af_heart", speed=1.0):
    """Returns mono samples at RATE for one paragraph."""
    return model.create(text, voice=voice, speed=speed, lang=LANGUAGES[voice[0]])[0]


def speed_value(value):
    speed = float(value)
    if not 0.5 <= speed <= 2.0:
        raise argparse.ArgumentTypeError("must be between 0.5 and 2.0")
    return speed


def main():
    parser = argparse.ArgumentParser(description="Read text aloud into an audio file")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="Text to read")
    source.add_argument("--input", help="UTF-8 text file to read")
    parser.add_argument("--output", required=True, help="Audio file to write, .wav or .mp3")
    parser.add_argument("--voice", default="af_heart", choices=VOICES, metavar="VOICE",
                        help="Voice (default: af_heart). First letter: a American, b British, "
                             "e Spanish, f French, h Hindi, i Italian, p Brazilian Portuguese. "
                             "Second: f female, m male. One of: " + ", ".join(VOICES))
    parser.add_argument("--speed", type=speed_value, default=1.0,
                        help="0.5 to 2.0 (default: 1.0)")
    parser.add_argument("--model", default="large", choices=list(MODELS),
                        help="large (default), or small: a third of the download and about "
                             "three times faster on Apple silicon, but slower on Intel")
    args = parser.parse_args()

    output = Path(args.output)
    file_format = {".wav": "WAV", ".mp3": "MP3"}.get(output.suffix.lower())
    if not file_format:
        sys.exit("--output must end in .wav or .mp3. Convert to anything else with ffmpeg.")
    text = args.text if args.input is None else Path(args.input).read_text(encoding="utf-8-sig")
    parts = paragraphs(text)
    if not parts:
        sys.exit("There is no text to read.")

    try:
        import kokoro_onnx  # noqa: F401
        import numpy
        import soundfile
    except ImportError:
        # Here, since a recipe that loads this file by path can't import it.
        from _setup import missing

        sys.exit(missing("kokoro-onnx is not installed", "pip install kokoro-onnx soundfile", "tts"))

    for kind, found in misread_parts(text):
        print(f"May be misread ({kind}): {found}. Write it the way it is said.", file=sys.stderr)

    model = load_model(args.model)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f".{output.name}.partial")
    seconds = 0.0
    try:
        with soundfile.SoundFile(partial, "w", RATE, 1, format=file_format) as audio:
            for index, part in enumerate(parts):
                if index:
                    audio.write(numpy.zeros(int(PARAGRAPH_PAUSE * RATE), dtype="float32"))
                audio.write(speak(model, part, args.voice, args.speed))
            seconds = audio.frames / RATE
        os.replace(partial, output)
    finally:
        partial.unlink(missing_ok=True)
    print(f"{output} ({seconds:.1f} seconds)")


if __name__ == "__main__":
    main()
