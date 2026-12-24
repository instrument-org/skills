#!/usr/bin/env python3
"""Generate sentence embeddings for semantic search or similarity.

Outputs a JSON array of floats.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing


def main():
    parser = argparse.ArgumentParser(description="Embed text as a vector")
    parser.add_argument("--text", help="Text to embed")
    parser.add_argument("--input", help="File with one text per line")
    parser.add_argument("--model", default="BAAI/bge-small-en-v1.5")
    args = parser.parse_args()

    if not args.text and not args.input:
        sys.exit("Provide --text or --input")

    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        sys.exit(missing("sentence-transformers not installed", "pip install sentence-transformers", "text"))

    model = SentenceTransformer(args.model)

    if args.input:
        with open(args.input, encoding="utf-8-sig") as f:
            texts = [line.strip() for line in f if line.strip()]
    else:
        texts = [args.text]

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    if len(texts) == 1:
        print(json.dumps(embeddings[0].tolist()))
    else:
        print(json.dumps([e.tolist() for e in embeddings]))


if __name__ == "__main__":
    main()
