# Read text aloud

`text-to-speech.py` makes narration, voiceovers and audio versions of a document with Kokoro, on the user's computer. It writes `.wav` or `.mp3`:

```bash
pip install kokoro-onnx soundfile
python "<local-ml-skill-path>/scripts/text-to-speech.py" --input narration/script.txt --voice af_heart --output narration/narration.mp3
```

The first run downloads about 355 MB. After that a minute of speech takes 10 to 25 seconds on a laptop CPU.

Do not use macOS `say` in its place: its license limits the voices to personal, non-commercial use, and in the sandbox it exits successfully with an empty file.

## Write the script before speaking it

The voice reads what is written, so turn the source into words a person would say, in a text file of its own. Read the whole file once before running it.

| Written               | Spoken                                                 |
| --------------------- | ------------------------------------------------------ |
| `3:30 p.m., Jan. 14`  | `three thirty PM, January fourteenth`                  |
| `billing@example.com` | `billing at example dot com`                           |
| `555-0142`, `INV-204` | `five five five, oh one four two`, `I N V two oh four` |
| A heading             | A sentence that introduces the part, or nothing        |
| A table, list or link | What it says, in a sentence                            |

Plain amounts and percentages (`$1,249.50`, `12%`) are read correctly in English. The script warns about addresses, abbreviations with periods and Markdown it finds, but not about every awkward reading. A blank line gives a longer pause, so use one between paragraphs.

When a name comes out wrong, respell it the way it sounds in the script file. The user is the only one who can hear that, so for anything they will publish, give them a sentence or two in the chosen voice before a long run.

## Choose a voice

Default to `af_heart`. When the user asks for another kind of voice, pick by its two-letter prefix, the language and then `f` or `m`, and offer two or three short samples of one sentence from their own text instead of describing voices:

- American: `af_heart`, `af_bella`, `am_michael`, `am_fenrir`. British: `bf_emma`, `bm_george`.
- Spanish `ef_dora`, French `ff_siwis`, Hindi `hf_alpha`, Italian `if_sara`, Brazilian Portuguese `pf_dora`.

[`reference.md`](../reference.md) lists the rest. A voice reads only its own language, so match it to the text. The script does not read Japanese, Mandarin or any other language, and nothing here clones a real person's voice.

## Several voices in one recording

A dialogue or interview loads the model once and joins the lines. Run this as `python dialogue/dialogue.py "<local-ml-skill-path>/scripts/text-to-speech.py"`:

```python
import runpy
import sys

import numpy as np
import soundfile as sf

tts = runpy.run_path(sys.argv[1])
lines = [
    ("af_heart", "Welcome back. Today we are talking about maple trees."),
    ("am_michael", "And I brought three questions about them."),
]

model = tts["load_model"]()
pause = np.zeros(int(0.4 * tts["RATE"]), dtype="float32")
clips = [part for voice, text in lines for part in (tts["speak"](model, text, voice), pause)]
sf.write("dialogue/dialogue.mp3", np.concatenate(clips), tts["RATE"])
```

Fit narration to a video or slides the same way: one clip for each scene, measured with `len(clip) / RATE`, then placed with the `ffmpeg` skill. When a line runs long, shorten the wording before raising `--speed`.

## Verification

Check a narration's length against its text (about 150 words a minute). Where a wrong figure or name would matter, run `speech-to-text.py` over it ([transcription.md](transcription.md)) and compare: a transcript that disagrees with the script marks a line to respell.
