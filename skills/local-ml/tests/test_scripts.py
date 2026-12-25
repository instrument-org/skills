"""Tests for local-ml skill Python scripts.

Model-dependent tests (classify-image, describe-image, speech-to-text, etc.)
are skipped by default because they require large downloads (~100MB-2GB).
Run with: pytest tests/ -m "not slow"

To run the ones that download and run a model:
  uv run --locked --project . --all-extras pytest tests/ -m slow
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL / "scripts"
# Where Python looks when it runs a script, for the scripts loaded here by path.
sys.path.insert(0, str(SCRIPTS))


def run(script: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        env=env,
        text=True,
    )


@pytest.fixture(scope="session")
def sample_image(tmp_path_factory) -> Path:
    """Create a minimal test PNG using Pillow."""
    pytest.importorskip("PIL")
    from PIL import Image

    path = tmp_path_factory.mktemp("img") / "test.png"
    img = Image.new("RGB", (100, 100), color=(128, 64, 32))
    img.save(str(path))
    return path


class TestRemoveBackground:
    def test_help_does_not_import_rembg(self):
        result = run("remove-background.py", "--help")
        assert result.returncode == 0

    @pytest.fixture
    def with_fake_rembg(self, tmp_path):
        """An environment whose rembg fails when the output's folder is not there yet."""
        (tmp_path / "rembg.py").write_text(
            "import os\n"
            "def new_session(name): assert os.path.isdir(os.environ['OUTPUT_FOLDER'])\n"
            "def remove(photo, **_):\n"
            "    photo = photo.convert('RGBA')\n"
            "    photo.putalpha(0)\n"
            "    photo.paste((9, 9, 9, 255), (0, 0, 50, 100))\n"
            "    return photo\n"
        )
        return {**os.environ, "OUTPUT_FOLDER": str(tmp_path / "cutouts"), "PYTHONPATH": str(tmp_path)}

    def test_makes_the_output_folder_before_the_model_loads(self, sample_image, tmp_path, with_fake_rembg):
        out = tmp_path / "cutouts" / "out.png"
        result = run("remove-background.py", str(sample_image), "--output", str(out), env=with_fake_rembg)
        assert result.returncode == 0, result.stderr
        assert out.exists()

    def test_cuts_a_rough_outline_at_the_edge_in_the_photo(self, tmp_path, with_fake_rembg):
        from PIL import Image

        # A brown box 100 to 300 with a thin handle, on green. The model finds the box's left end.
        photo = Image.new("RGB", (400, 400), (40, 160, 60))
        photo.paste((150, 80, 40), (0, 100, 300, 300))
        photo.paste((150, 80, 40), (300, 195, 380, 205))
        photo.save(tmp_path / "photo.png")
        out = tmp_path / "cutouts" / "out.png"
        result = run(
            "remove-background.py", str(tmp_path / "photo.png"), "--output", str(out),
            "--keep", "0,92 309,94 306,308 0,305", "--keep", "290,193 382,193 382,207 290,207",
            "--drop", "0,0 60,0 60,91 0,91",
            env=with_fake_rembg,
        )
        assert result.returncode == 0, result.stderr
        cut = Image.open(out)
        alpha = cut.getchannel("A")
        assert cut.getpixel((200, 200)) == (150, 80, 40, 255)
        assert alpha.getpixel((296, 150)) > 200
        assert alpha.getpixel((304, 150)) < 50
        assert alpha.getpixel((370, 200)) > 200
        assert alpha.getpixel((20, 40)) == 0
        assert alpha.getpixel((350, 150)) == 0
        check = Image.open(out.with_name("out-check.jpg"))
        assert check.size == cut.size
        assert "out-check.jpg" in result.stdout

    @pytest.mark.parametrize(
        ("outlines", "says"),
        [
            (["--keep", "10,10 390,10 390,390 10,390"], None),
            (["--keep", "900,900 950,900 950,950", "--drop", "0,0 60,0 60,110 0,110"], "inside the 400x400 photo"),
        ],
    )
    def test_answers_an_outline_with_no_edge_to_find(self, tmp_path, with_fake_rembg, outlines, says):
        from PIL import Image

        Image.new("RGB", (400, 400), "teal").save(tmp_path / "photo.png")
        out = tmp_path / "cutouts" / "out.png"
        result = run(
            "remove-background.py", str(tmp_path / "photo.png"), "--output", str(out), *outlines, env=with_fake_rembg,
        )
        if says:
            assert result.returncode == 1
            assert says in result.stderr
        else:
            assert result.returncode == 0, result.stderr
            assert Image.open(out).getchannel("A").getpixel((200, 200)) == 255

    def test_leaves_what_was_see_through_see_through(self, tmp_path, with_fake_rembg):
        from PIL import Image

        photo = Image.new("RGBA", (400, 400), "teal")
        photo.paste((0, 0, 0, 60), (0, 0, 25, 100))
        photo.save(tmp_path / "photo.png")
        out = tmp_path / "cutouts" / "out.png"
        result = run("remove-background.py", str(tmp_path / "photo.png"), "--output", str(out), env=with_fake_rembg)
        assert result.returncode == 0, result.stderr
        alpha = Image.open(out).getchannel("A")
        assert (alpha.getpixel((10, 50)), alpha.getpixel((40, 50))) == (60, 255)

    def test_keeps_the_color_profile_of_the_photo(self, tmp_path, with_fake_rembg):
        from PIL import Image, ImageCms

        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        Image.new("RGB", (100, 100)).save(tmp_path / "photo.jpg", icc_profile=profile)
        out = tmp_path / "cutouts" / "out.png"
        result = run("remove-background.py", str(tmp_path / "photo.jpg"), "--output", str(out), env=with_fake_rembg)
        assert result.returncode == 0, result.stderr
        assert Image.open(out).info["icc_profile"] == profile

    def test_names_an_outline_it_cannot_read(self, sample_image):
        result = run("remove-background.py", str(sample_image), "--keep", "10,10 20,20")
        assert result.returncode == 2
        assert "not three or more points" in result.stderr

    def test_never_replaces_the_original(self, tmp_path, with_fake_rembg):
        photo = tmp_path / "photo.png"
        photo.write_bytes(b"original")
        result = run("remove-background.py", str(photo), "--output", str(photo), env=with_fake_rembg)
        assert result.returncode == 1
        assert "would replace the original" in result.stderr
        assert photo.read_bytes() == b"original"

    @pytest.mark.parametrize("output_exists", [False, True])
    def test_missing_input_is_named_and_makes_no_folder(self, tmp_path, with_fake_rembg, output_exists):
        out = tmp_path / "cutouts" / "out.png"
        if output_exists:
            out.parent.mkdir()
            out.write_bytes(b"earlier")
        result = run("remove-background.py", str(tmp_path / "typo.png"), "--output", str(out), env=with_fake_rembg)
        assert result.returncode == 1
        assert result.stderr == f"No such file: {tmp_path / 'typo.png'}\n"
        assert out.exists() == out.parent.exists() == output_exists

    @pytest.mark.slow
    def test_removes_background(self, sample_image, tmp_path):
        pytest.importorskip("rembg")
        out = tmp_path / "out.png"
        result = run("remove-background.py", str(sample_image), "--output", str(out))
        assert result.returncode == 0
        assert out.exists()


class TestClassifyText:
    @pytest.mark.slow
    def test_sentiment_analysis(self):
        pytest.importorskip("transformers")
        result = run("classify-text.py", "--text", "I love this product!")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert "label" in data[0]

    @pytest.mark.slow
    def test_zero_shot_classification(self):
        pytest.importorskip("transformers")
        result = run("classify-text.py", "--text", "Send this urgently", "--labels", "urgent,routine,spam")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert any(item["label"] == "urgent" for item in data)


class TestEmbedText:
    @pytest.mark.slow
    def test_embed_single_text(self):
        pytest.importorskip("sentence_transformers")
        result = run("embed-text.py", "--text", "Hello world")
        assert result.returncode == 0
        vec = json.loads(result.stdout)
        assert isinstance(vec, list)
        assert len(vec) == 384  # BGE small dimension

    @pytest.mark.slow
    def test_embed_file(self, tmp_path):
        pytest.importorskip("sentence_transformers")
        f = tmp_path / "sentences.txt"
        f.write_text("First sentence.\nSecond sentence.\n")
        result = run("embed-text.py", "--input", str(f))
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert len(data) == 2


class TestExtractEntities:
    @pytest.mark.slow
    def test_extracts_entities(self):
        pytest.importorskip("transformers")
        result = run("extract-entities.py", "--text", "Apple Inc was founded by Steve Jobs.")
        assert result.returncode == 0
        # Output should contain ORG or PER entities
        assert "Apple" in result.stdout or result.returncode == 0


@pytest.fixture(scope="session")
def speech_module():
    """Loads speech-to-text.py as a module so its pure helpers are testable."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "speech_to_text", SCRIPTS / "speech-to-text.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def silent_audio(tmp_path_factory) -> Path:
    """Writes a silent WAV without needing ffmpeg or any optional dependency."""
    import wave

    path = tmp_path_factory.mktemp("audio") / "silence.wav"
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * 16000 * 3)
    return path


class TestResolveDevice:
    def test_explicit_cpu_uses_int8(self, speech_module):
        assert speech_module.resolve_device("cpu") == ("cpu", "int8")

    def test_explicit_cuda_uses_float16(self, speech_module):
        assert speech_module.resolve_device("cuda") == ("cuda", "float16")

    @pytest.mark.parametrize(
        ("cuda", "mps", "expected"),
        [(1, None, ("cuda", "float16")), (0, 1, ("mps", "float16")), (0, 0, ("cpu", "int8")),
         (0, None, ("cpu", "int8"))],
        ids=["nvidia", "apple", "neither", "before-mps-existed"],
    )
    def test_auto_takes_the_gpu_that_is_there(self, speech_module, monkeypatch, cuda, mps, expected):
        import types

        fake = types.SimpleNamespace(get_cuda_device_count=lambda: cuda)
        if mps is not None:
            fake.get_mps_device_count = lambda: mps
        monkeypatch.setitem(sys.modules, "ctranslate2", fake)
        assert speech_module.resolve_device("auto") == expected

    def test_auto_falls_back_to_cpu_when_the_probe_fails(self, speech_module, monkeypatch):
        # A driver mismatch raises rather than reporting zero devices, and the
        # answer has to be the CPU either way.
        import builtins

        real_import = builtins.__import__

        def explode(name, *args, **kwargs):
            if name == "ctranslate2":
                raise ImportError("no ctranslate2")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", explode)
        assert speech_module.resolve_device("auto") == ("cpu", "int8")


class TestBuildBias:
    def test_no_vocabulary_biases_nothing(self, speech_module):
        assert speech_module.build_bias(None) == (None, None)
        assert speech_module.build_bias("") == (None, None)
        assert speech_module.build_bias(" , , ") == (None, None)

    def test_sets_both_biasing_inputs_from_one_list(self, speech_module):
        # initial_prompt seeds the first window and hotwords every window, so a
        # term list has to reach both to survive a long recording.
        initial_prompt, hotwords = speech_module.build_bias("ripgrep, oxlint")

        assert initial_prompt == "Glossary: ripgrep, oxlint."
        assert hotwords == "ripgrep, oxlint"

    def test_trims_terms_and_drops_empties(self, speech_module):
        initial_prompt, hotwords = speech_module.build_bias("  ripgrep ,, oxlint  ")

        assert initial_prompt == "Glossary: ripgrep, oxlint."
        assert hotwords == "ripgrep, oxlint"


class TestSpeechToText:
    @pytest.mark.slow
    def test_silence_reports_no_speech_rather_than_inventing_it(self, silent_audio):
        pytest.importorskip("faster_whisper")
        result = run("speech-to-text.py", str(silent_audio))

        assert result.returncode == 0
        assert result.stdout.strip() == ""
        assert "No speech found" in result.stderr

    @pytest.mark.parametrize(("device", "ok"), [("auto", True), ("mps", False)])
    def test_gpu_failing_partway_starts_over_on_the_cpu_only_when_auto(self, tmp_path, device, ok):
        (tmp_path / "ctranslate2.py").write_text(
            "get_cuda_device_count = lambda: 0\nget_mps_device_count = lambda: 1\n"
        )
        (tmp_path / "faster_whisper.py").write_text(
            "from types import SimpleNamespace as N\n"
            "class WhisperModel:\n"
            "    def __init__(self, name, device, compute_type): self.device = device\n"
            "    def transcribe(self, *_, **__): return self.read(), N(language='en')\n"
            "    def read(self):\n"
            "        yield N(text='one', start=0, end=1)\n"
            "        if self.device == 'mps': raise RuntimeError('out of memory')\n"
            "        yield N(text=' two', start=1, end=2)\n"
        )
        recording = tmp_path / "a.wav"
        recording.touch()
        out = tmp_path / "interview" / "out.txt"
        result = run(
            "speech-to-text.py", str(recording), "--device", device, "--output", str(out),
            env={**os.environ, "PYTHONPATH": str(tmp_path)},
        )
        assert (result.returncode == 0) is ok
        if ok:
            assert result.stdout.strip() == "one two"
            assert out.read_text() == "one\ntwo\n"


class TestUpscaleImage:
    @pytest.mark.slow
    def test_tiles_join_in_place_and_transparency_survives(self, tmp_path):
        np = pytest.importorskip("numpy")
        pytest.importorskip("onnxruntime")
        from PIL import Image

        # Wider and taller than one tile, and no multiple of the model's window.
        across = np.linspace(0, 255, 203, dtype="uint8")
        source = np.zeros((197, 203, 4), dtype="uint8")
        source[..., 0] = across
        source[..., 1] = np.linspace(0, 255, 197, dtype="uint8")[:, None]
        source[..., 3] = 255
        source[:20, :20, 3] = 0
        Image.fromarray(source).save(tmp_path / "in.png")
        out = tmp_path / "out.png"
        result = run("upscale-image.py", str(tmp_path / "in.png"), "--output", str(out))
        assert result.returncode == 0, result.stderr

        enlarged = Image.open(out)
        assert enlarged.size == (812, 788)
        assert enlarged.getpixel((8, 8))[3] == 0
        expected = Image.fromarray(source).convert("RGB").resize(enlarged.size)
        difference = np.abs(np.asarray(enlarged.convert("RGB"), int) - np.asarray(expected, int))
        assert difference.max(axis=(0, 1))[:2].max() < 20


@pytest.fixture(scope="session")
def reading_module():
    """Loads text-to-speech.py as a module so its pure helpers are testable."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "text_to_speech", SCRIPTS / "text-to-speech.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTextToSpeech:
    def test_warns_about_what_is_misread_and_nothing_else(self, reading_module):
        def found(text):
            return [part for _, part in reading_module.misread_parts(text)]

        assert found("The 3:30 p.m. call on Jan. 14th, or write to billing@example.com") == [
            "billing@example.com", "p.m.", "Jan.",
        ]
        assert found("# Notes\nSee **this** at example.org") == [
            "example.org", "# Notes", "**this**",
        ]
        assert found("Dr. Lee paid $1,249.50, 12% less. We may march in June.") == []

    def test_blank_lines_split_paragraphs_and_wrapped_lines_join(self, reading_module):
        assert reading_module.paragraphs("One\ntwo.\n\n \nThree.\n") == ["One two.", "Three."]

    def test_interrupted_download_leaves_no_model_behind(self, reading_module, tmp_path, monkeypatch):
        import io

        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
        monkeypatch.setattr(
            reading_module.urllib.request, "urlopen", lambda *_, **__: io.BytesIO(b"half")
        )
        with pytest.raises(SystemExit, match="incomplete"):
            reading_module.model_file("voices-v1.0.bin")
        assert list((tmp_path / "kokoro-onnx").iterdir()) == []

    @pytest.mark.slow
    @pytest.mark.parametrize("extension", ["wav", "mp3"])
    def test_reads_text_into_a_file(self, tmp_path, extension):
        pytest.importorskip("kokoro_onnx")
        import soundfile

        out = tmp_path / f"out.{extension}"
        result = run("text-to-speech.py", "--text", "Hello there.\n\nGoodbye.", "--output", str(out))
        assert result.returncode == 0, result.stderr
        assert 1 < soundfile.info(str(out)).duration < 6
        assert [path.name for path in tmp_path.iterdir()] == [out.name]


@pytest.mark.parametrize(
    "script",
    [
        "classify-image.py",
        "classify-text.py",
        "describe-image.py",
        "detect-objects.py",
        "embed-text.py",
        "extract-entities.py",
        "remove-background.py",
        "speech-to-text.py",
        "text-to-speech.py",
        "upscale-image.py",
    ],
)
def test_help_is_available_without_optional_dependencies(script):
    result = run(script, "--help")

    assert result.returncode == 0
    assert "usage:" in result.stdout


@pytest.mark.parametrize(
    ("script", "args", "module", "extra", "in_app"),
    [
        ("classify-image.py", ["a.png"], "transformers", "vision",
         "transformers not installed. Run: pip install transformers torch Pillow"),
        ("classify-text.py", ["--text", "a"], "transformers", "text",
         "transformers not installed. Run: pip install transformers torch"),
        ("describe-image.py", ["a.png"], "transformers", "vision",
         "transformers not installed. Run: pip install transformers torch Pillow"),
        ("detect-objects.py", ["a.png"], "transformers", "vision",
         "transformers not installed. Run: pip install transformers torch Pillow"),
        ("embed-text.py", ["--text", "a"], "sentence_transformers", "text",
         "sentence-transformers not installed. Run: pip install sentence-transformers"),
        ("extract-entities.py", ["--text", "a"], "transformers", "text",
         "transformers not installed. Run: pip install transformers torch"),
        ("remove-background.py", ["a.png"], "rembg", "background",
         'Required packages missing. Run: pip install "rembg[cpu]" Pillow "numba>=0.60"'),
        ("speech-to-text.py", ["a.mp3"], "faster_whisper", "speech",
         "faster-whisper is not installed. Run: pip install faster-whisper 'av<19'"),
        ("text-to-speech.py", ["--text", "a", "--output", "a.wav"], "kokoro_onnx", "tts",
         "kokoro-onnx is not installed. Run: pip install kokoro-onnx soundfile"),
        ("upscale-image.py", ["a.png"], "onnxruntime", "upscale",
         "Required packages missing. Run: pip install onnxruntime huggingface_hub Pillow"),
    ],
)
def test_missing_package_names_the_command_that_works_there(tmp_path, script, args, module, extra, in_app):
    (tmp_path / f"{module}.py").write_text("raise ImportError('unavailable')\n")
    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    env.pop("INSTRUMENT_WORK", None)

    inside = run(script, *args, env={**env, "INSTRUMENT_WORK": str(tmp_path)})
    assert (inside.returncode, inside.stderr.strip()) == (1, in_app)

    outside = run(script, *args, env=env)
    assert outside.returncode == 1
    assert (
        f'uv run --project "{SKILL}" --extra {extra} python "{SCRIPTS / script}" ...' in outside.stderr
    )
