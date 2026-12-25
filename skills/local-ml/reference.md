# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `classify-image.py` Classify an image using a zero-shot or ImageNet model.

```text
usage: classify-image.py [-h] [--labels LABELS] [--model MODEL]
                         [--top-k TOP_K]
                         input

Classify an image

positional arguments:
  input            Input image file

options:
  -h, --help       show this help message and exit
  --labels LABELS  Comma-separated labels for zero-shot classification
  --model MODEL    HuggingFace model ID override
  --top-k TOP_K
```

## `classify-text.py` Classify text using sentiment analysis or zero-shot labels.

```text
usage: classify-text.py [-h] --text TEXT [--labels LABELS] [--multi-label]
                        [--model MODEL] [--top-k TOP_K]

Classify text

options:
  -h, --help       show this help message and exit
  --text TEXT      Text to classify
  --labels LABELS  Comma-separated labels for zero-shot classification
  --multi-label
  --model MODEL    HuggingFace model ID override
  --top-k TOP_K
```

## `describe-image.py` Generate a natural-language description of an image (image captioning).

```text
usage: describe-image.py [-h] [--model MODEL] input

Describe an image

positional arguments:
  input          Input image file

options:
  -h, --help     show this help message and exit
  --model MODEL
```

## `detect-objects.py` Detect objects in an image and return bounding boxes with labels.

```text
usage: detect-objects.py [-h] [--model MODEL] [--threshold THRESHOLD] input

Detect objects in an image

positional arguments:
  input                 Input image file

options:
  -h, --help            show this help message and exit
  --model MODEL
  --threshold THRESHOLD
                        Confidence threshold (default: 0.9)
```

## `embed-text.py` Generate sentence embeddings for semantic search or similarity.

```text
usage: embed-text.py [-h] [--text TEXT] [--input INPUT] [--model MODEL]

Embed text as a vector

options:
  -h, --help     show this help message and exit
  --text TEXT    Text to embed
  --input INPUT  File with one text per line
  --model MODEL
```

## `extract-entities.py` Extract named entities such as people, organizations, and locations from text.

```text
usage: extract-entities.py [-h] [--text TEXT] [--input INPUT] [--model MODEL]
                           [--json]

Extract named entities from text

options:
  -h, --help     show this help message and exit
  --text TEXT    Text to process
  --input INPUT  Input text file
  --model MODEL
  --json
```

## `remove-background.py` Cut the subject out of a photo, as a PNG with nothing behind it, and draw a picture to check it by.

```text
usage: remove-background.py [-h] [--output OUTPUT] [--keep "X,Y X,Y X,Y"]
                            [--drop "X,Y X,Y X,Y"]
                            [--model {u2net,u2net_human_seg,isnet-general-use,birefnet-general,birefnet-general-lite}]
                            [--alpha-matting]
                            input

Remove image background

positional arguments:
  input                 Input image (PNG, JPG, WEBP)

options:
  -h, --help            show this help message and exit
  --output OUTPUT       Output PNG path (default: <input>-nobg.png)
  --keep "X,Y X,Y X,Y"  Rough outline of a part to keep whatever the model
                        says, in the photo's pixels; repeat for more
  --drop "X,Y X,Y X,Y"  Rough outline of a part to leave out whatever the
                        model says; repeat for more
  --model {u2net,u2net_human_seg,isnet-general-use,birefnet-general,birefnet-general-lite}
                        u2net: about 2 GB of memory (default). birefnet-
                        general and birefnet-general-lite: best edges for hair
                        and fur, but need about 9 GB of memory free, so only
                        on a computer with 16 GB or more. u2net_human_seg:
                        people. isnet-general-use: about 4 GB.
  --alpha-matting       Refine edges to reduce halos/fringing (slower; helps
                        u2net/isnet).
```

## `speech-to-text.py` Transcribe audio to text using Whisper.

```text
usage: speech-to-text.py [-h]
                         [--model {tiny,base,small,medium,large,large-v3,turbo}]
                         [--language LANGUAGE] [--vocabulary VOCABULARY]
                         [--device {auto,cpu,cuda,mps}] [--no-vad] [--json]
                         [--output OUTPUT]
                         input

Transcribe audio to text

positional arguments:
  input                 Audio file

options:
  -h, --help            show this help message and exit
  --model {tiny,base,small,medium,large,large-v3,turbo}
                        Whisper model size (default: base)
  --language LANGUAGE   Language code, e.g. 'en', 'fr'
  --vocabulary VOCABULARY
                        Comma-separated names, products, and jargon the
                        recording uses, to bias spelling
  --device {auto,cpu,cuda,mps}
                        Compute device (default: auto)
  --no-vad              Disable voice activity detection, which is on by
                        default and skips silence
  --json                Output full JSON with timestamps
  --output OUTPUT       Write segments to this file as they are transcribed,
                        so a stopped run keeps its work
```

## `text-to-speech.py` Read text aloud into an audio file using Kokoro.

```text
usage: text-to-speech.py [-h] (--text TEXT | --input INPUT) --output OUTPUT
                         [--voice VOICE] [--speed SPEED]
                         [--model {large,small}]

Read text aloud into an audio file

options:
  -h, --help            show this help message and exit
  --text TEXT           Text to read
  --input INPUT         UTF-8 text file to read
  --output OUTPUT       Audio file to write, .wav or .mp3
  --voice VOICE         Voice (default: af_heart). First letter: a American, b
                        British, e Spanish, f French, h Hindi, i Italian, p
                        Brazilian Portuguese. Second: f female, m male. One
                        of: af_alloy, af_aoede, af_bella, af_heart,
                        af_jessica, af_kore, af_nicole, af_nova, af_river,
                        af_sarah, af_sky, am_adam, am_echo, am_eric,
                        am_fenrir, am_liam, am_michael, am_onyx, am_puck,
                        am_santa, bf_alice, bf_emma, bf_isabella, bf_lily,
                        bm_daniel, bm_fable, bm_george, bm_lewis, ef_dora,
                        em_alex, em_santa, ff_siwis, hf_alpha, hf_beta,
                        hm_omega, hm_psi, if_sara, im_nicola, pf_dora,
                        pm_alex, pm_santa
  --speed SPEED         0.5 to 2.0 (default: 1.0)
  --model {large,small}
                        large (default), or small: a third of the download and
                        about three times faster on Apple silicon, but slower
                        on Intel
```

## `upscale-image.py` Enlarge a small, blurry or heavily compressed photo to 2 or 4 times its size.

```text
usage: upscale-image.py [-h] [--output OUTPUT] [--scale {2,4}] input

Enlarge a photo with a super-resolution model

positional arguments:
  input            Input image (PNG, JPG, WEBP)

options:
  -h, --help       show this help message and exit
  --output OUTPUT  Output path, .png or .jpg (default: <input>-enlarged.png)
  --scale {2,4}    Times the original width and height (default: 4). 2 takes
                   as long, and comes out a little sharper
```
