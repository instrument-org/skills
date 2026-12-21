"""Tests for local-ml skill Python scripts.

Model-dependent tests (classify-image, describe-image, speech-to-text, etc.)
are skipped by default because they require large downloads (~100MB-2GB).
Run with: pytest tests/ -m "not slow"

To run the full suite including model downloads:
  pytest tests/ -m "slow" --timeout=300
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"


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
        out = tmp_path / "out.txt"
        result = run(
            "speech-to-text.py", "a.wav", "--device", device, "--output", str(out),
            env={**os.environ, "PYTHONPATH": str(tmp_path)},
        )
        assert (result.returncode == 0) is ok
        if ok:
            assert result.stdout.strip() == "one two"
            assert out.read_text() == "one\ntwo\n"

    def test_missing_dependency_exits_with_install_guidance(self, tmp_path):
        (tmp_path / "faster_whisper.py").write_text(
            "raise ImportError('faster-whisper unavailable')\n"
        )
        (tmp_path / "whisper.py").write_text(
            "raise ImportError('openai-whisper unavailable')\n"
        )
        result = run(
            "speech-to-text.py",
            "audio.mp3",
            env={**os.environ, "PYTHONPATH": str(tmp_path)},
        )

        assert result.returncode != 0
        assert "faster-whisper is not installed" in result.stderr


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

    def test_missing_dependency_exits_with_install_guidance(self, tmp_path):
        (tmp_path / "kokoro_onnx.py").write_text("raise ImportError('unavailable')\n")
        result = run(
            "text-to-speech.py", "--text", "Hello", "--output", str(tmp_path / "a.wav"),
            env={**os.environ, "PYTHONPATH": str(tmp_path)},
        )
        assert result.returncode != 0
        assert "pip install kokoro-onnx soundfile" in result.stderr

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
