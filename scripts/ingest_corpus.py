from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vcare_app.adapters.embeddings import HashEmbeddingAdapter
from vcare_app.seed import load_cases, load_corpus


def main() -> None:
    cases = load_cases(ROOT)
    manifest_entries, documents, chunks, corpus_version = load_corpus(ROOT, HashEmbeddingAdapter())
    print(f"Corpus version: {corpus_version}")
    print(f"Cases loaded: {len(cases)}")
    print(f"Manifest entries: {len(manifest_entries)}")
    print(f"Documents loaded: {len(documents)}")
    print(f"Chunks loaded: {len(chunks)}")


if __name__ == "__main__":
    main()

