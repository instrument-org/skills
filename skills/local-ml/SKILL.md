---
name: local-ml
description: "Run local AI models with no API key. Use to remove image backgrounds, enlarge small or blurry photos, detect or describe objects, transcribe audio, read text aloud as speech, or embed and classify text."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> --extra <name> python <script>`, where the extra is `background`, `speech`, `text`, `tts`, `upscale` or `vision`; run without it, a script names the one it needs. On a Mac the extras need Apple silicon and macOS 14 or newer. Transcribing also uses ffmpeg. Set `ORT_DISABLE_TELEMETRY=1` before a recipe of your own, or ONNX Runtime sends usage data to Microsoft."
---

# Local ML

Use Python libraries directly when the work needs batching, model reuse, custom scoring, or structured outputs. The supplied scripts are convenient for single-input operations with standard defaults.

Two jobs have a guide of their own. Read it before starting:

- **Audio or video to text:** [references/transcription.md](references/transcription.md) has when Instrument's own `transcribe` command is the better way, then Whisper: the install, choosing a model for the length, names it would misspell, and timestamps.
- **Text to speech:** [references/speech.md](references/speech.md) has the install, writing the script, voices, and several voices in one recording.

## Choose an approach

| Need                                                   | Approach                                                   |
| ------------------------------------------------------ | ---------------------------------------------------------- |
| One image, text, or audio file with standard output    | Run the matching script                                    |
| Many inputs or repeated inference                      | Write Python that loads the model once                     |
| Similarity, ranking, aggregation, or custom thresholds | Compose the library APIs                                   |
| A reusable artifact                                    | Write structured results to a file and record the model ID |

Packages you `pip install` go into your work folder's environment, so a custom recipe is a file of your own in the job's folder there, run from the work folder.

## Optional dependencies

The app installs the locked base dependency, Pillow. Install only the feature stack the task needs:

```bash
pip install "rembg[cpu]" "numba>=0.60"          # background removal
pip install onnxruntime huggingface_hub          # photo enlarging
pip install transformers torch                   # vision, classification, NER
pip install sentence-transformers                # embeddings and similarity
```

Inference stays local, but the first use downloads third-party model weights and contacts their model host. Downloads are model-dependent, commonly around 100 MB to 1 GB, and are cached outside the deliverable. `torch` itself is also large. State that cost before selecting a large model.

Two computers need `torch` installed differently, for `transformers` and `sentence-transformers` alike:

- **Intel Mac:** add `"transformers<5" "numpy<2"` to the install. Newer `transformers` refuses the last `torch` built for Intel Macs.
- **Linux:** add `--torch-backend cpu` to the install, unless the computer has an NVIDIA card. The default build brings NVIDIA libraries, about 3 GB.

## Recipes

### Reuse a classifier across a batch

This reads one text per line and writes ranked labels as JSON. Run it as `python support/classify-batch.py "<path to messages.txt>"`.

```python
import json
import sys
from pathlib import Path

from transformers import pipeline

model_id = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0"
labels = ["urgent", "routine", "spam"]
source_text = Path(sys.argv[1]).read_text(encoding="utf-8")
texts = [
    line.strip()
    for line in source_text.splitlines()
    if line.strip()
]

classifier = pipeline("zero-shot-classification", model=model_id)
predictions = classifier(
    texts,
    candidate_labels=labels,
    multi_label=True,
    batch_size=8,
)
records = [
    {
        "text": text,
        "labels": [
            {"label": label, "score": score}
            for label, score in zip(result["labels"], result["scores"])
        ],
        "model": model_id,
    }
    for text, result in zip(texts, predictions)
]
Path("support/classifications.json").write_text(
    json.dumps(records, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
```

Use `multi_label=False` when labels are mutually exclusive. Calibrate a decision threshold from the observed scores instead of treating the top label as certain.

### Rank text by semantic similarity

Normalized embeddings make the dot product a cosine-similarity score. The default here matches `embed-text.py`: BGE small, whose vectors have 384 dimensions. Run it as `python search/rank.py "<path to articles.txt>"`.

```python
import json
import sys
from pathlib import Path

from sentence_transformers import SentenceTransformer

model_id = "BAAI/bge-small-en-v1.5"
query = "How do I reset my password?"
source_text = Path(sys.argv[1]).read_text(encoding="utf-8")
documents = [
    line.strip()
    for line in source_text.splitlines()
    if line.strip()
]

model = SentenceTransformer(model_id)
vectors = model.encode([query, *documents], normalize_embeddings=True)
scores = vectors[1:] @ vectors[0]
ranked = sorted(
    (
        {"text": text, "score": float(score), "model": model_id}
        for text, score in zip(documents, scores)
    ),
    key=lambda item: item["score"],
    reverse=True,
)
Path("search/ranked.json").write_text(
    json.dumps(ranked, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
```

### Cut something out of a photo

Never for a passport, visa or ID photo: the offices refuse one altered by software, its background included. Say the wall behind is the problem and to take it again in front of a plain, light one; cropping to size is fine.

```bash
python "<local-ml-skill-path>/scripts/remove-background.py" "<path to photo.jpg>" --output cutout/basket.png
```

Look at the `-check.jpg` it writes beside the cut-out: what was left out is magenta, under a grid of the photo's pixels. The model keeps what stands out, not what the person named: a basket of fruit is the basket too, and it may keep only the fruit. Name each part of what they asked for, put back any that is magenta by its outline, read off the grid, and run it again until all of them are in; `--drop` takes out what they did not name:

```bash
python "<local-ml-skill-path>/scripts/remove-background.py" "<path to photo.jpg>" --output cutout/basket.png \
  --keep "210,560 250,520 980,520 1010,560 930,800 290,800" --drop "1100,0 1280,0 1280,300"
```

The outline can be rough, a few points within 3% of the photo's size: the cut follows the edge in the photo closest to it. An outline does better than a bigger model for a missing part: the `birefnet` models have the best edges for hair and fur, but need about 9 GB of memory free and stop a computer with 8. For a batch of your own, load one `new_session("u2net")` and give it to every `remove`; name the model, since the one `rembg` picks by itself is not licensed for commercial use. Convert an iPhone's `.heic` photos with the `images` skill first.

### Enlarge a photo

`upscale-image.py` makes a small, blurry or heavily compressed photo 2 or 4 times larger and sharper, on the user's computer:

```bash
python "<local-ml-skill-path>/scripts/upscale-image.py" "<path to photo.jpg>" --output print/photo-large.png
```

It keeps to what is in the photo, so faces stay the same person, where an image model asked to "enhance" one redraws it. Use it for a photo that has to print or fill a screen. It is slow on a photo that is already large: a 600 x 400 photo takes 25 to 90 seconds, a 1600 x 1200 one eight times that, so tell the user the estimate it prints.

It cannot recover what was never captured. Small lettering comes out crisp and wrong, so never read a name, plate or number off an enlarged photo, and tell the user when one matters. Compare the result with the original before handing it over. For a logo or line art, find or redraw a vector instead.

## Traps

- Do not remove a background that is already clean. Inspect the source first (`Image.open(path).mode` for an alpha channel; view it for a solid backdrop). Product and catalog images are often already isolated on white or already transparent, and re-segmenting them only adds edge fringing and color halos. When the goal is a solid background, flatten or composite the existing image onto that color (the `images` skill) instead of running removal.
- Load each model once. Repeated script invocations repeat initialization and may repeat expensive setup.
- Model output is probabilistic. Preserve scores and review low-confidence or high-impact results.
- The default NER model recognizes people, organizations, locations, and miscellaneous entities. It does not provide a date category.
- Avoid arbitrary models that require `trust_remote_code=True` unless their code has been deliberately reviewed.
- Long inputs may be truncated by a model. Chunk them with overlap and retain source offsets when traceability matters.
- Model caches and optional packages can consume several gigabytes. Do not install every feature stack by default.

## Verification

- Record the exact model ID and meaningful parameters in structured output.
- Confirm result counts match input counts and inspect score distributions.
- Inspect masks and object boxes visually instead of trusting file existence.
- Confirm output files contain usable data and not only successful exit codes.

## Script index

Use these for closed, single-input operations. Full options are in [`reference.md`](reference.md).

- `classify-image.py`: Classify an image using a zero-shot or ImageNet model.
- `classify-text.py`: Classify text using sentiment analysis or zero-shot labels.
- `describe-image.py`: Generate a natural-language description of an image (image captioning).
- `detect-objects.py`: Detect objects in an image and return bounding boxes with labels.
- `embed-text.py`: Generate sentence embeddings for semantic search or similarity.
- `extract-entities.py`: Extract named entities such as people, organizations, and locations from text.
- `remove-background.py`: Cut the subject out of a photo, as a PNG with nothing behind it, and draw a picture to check it by.
- `speech-to-text.py`: Transcribe audio to text using Whisper.
- `text-to-speech.py`: Read text aloud into an audio file using Kokoro.
- `upscale-image.py`: Enlarge a small, blurry or heavily compressed photo to 2 or 4 times its size.
