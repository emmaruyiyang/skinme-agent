"""Build the local Chroma knowledge index from documents.

    uv run --extra build python scripts/build_knowledge_index.py data/raw/corpus/book.pdf \\
        --title "Cosmetic Formulation of Skin Care Products" --pages 26-433 --page-offset 25 \\
        --toc data/raw/corpus/book.toc.json --reset

Reads .txt, .md and .pdf files (a file or a folder), splits them into ~1,200-character
chunks with overlap, drops chunks that are mostly citations (reference lists), embeds
each chunk with Gemini (EMBEDDING_MODEL, EMBEDDING_DIM) and writes them to CHROMA_DIR.
Each chunk keeps its source title, chapter and printed page, so answers can cite them.
The corpus may be copyrighted course material: keep it in data/ (git-ignored).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skinme.config import get_settings  # noqa: E402
from skinme.llm import embed  # noqa: E402

CHUNK, OVERLAP = 1200, 200
_CITATION = re.compile(r"\bet al\b|\b(19|20)\d{2}\s*;\s*\d+|\b\d+\s*:\s*\d+\s*[–-]\s*\d+")


def clean(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # ligatures: "ﬁ" -> "fi"
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # words split across lines
    return re.sub(r"[ \t]+", " ", text)


def read_pages(path: Path, pages: tuple[int, int] | None) -> list[tuple[int, str]]:
    """(1-based page number, text) for each page kept."""
    if path.suffix.lower() != ".pdf":
        return [(1, clean(path.read_text(encoding="utf-8", errors="ignore")))]
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    reader = PdfReader(path)
    first, last = pages or (1, len(reader.pages))
    return [
        (i + 1, clean(reader.pages[i].extract_text() or "")) for i in range(first - 1, min(last, len(reader.pages)))
    ]


_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"“])")


def chunks(pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Sentence-packed chunks of up to CHUNK chars, across page breaks.

    Each chunk starts with the last sentences of the previous one (about OVERLAP chars)
    and keeps the page its new text starts on. Sentences never get cut.
    """
    sents: list[tuple[int, str]] = []
    for n, text in pages:
        flat = re.sub(r"\s*\n\s*", " ", text).strip()
        for s in _SENTENCE.split(flat):
            s = s.strip()
            while len(s) > CHUNK:  # a run-on "sentence" (tables, lists): cut at a space
                cut = s.rfind(" ", 0, CHUNK)
                cut = cut if cut > CHUNK // 2 else CHUNK
                sents.append((n, s[:cut]))
                s = s[cut:].strip()
            if s:
                sents.append((n, s))

    out: list[tuple[int, str]] = []
    cur: list[tuple[int, str]] = []
    size = 0
    for n, s in sents:
        if cur and size + len(s) + 1 > CHUNK:
            out.append((next(pg for pg, _ in cur), " ".join(x for _, x in cur)))
            carry, carried = [], 0
            for item in reversed(cur):  # overlap: whole trailing sentences
                if carried + len(item[1]) > OVERLAP:
                    break
                carry.insert(0, item)
                carried += len(item[1]) + 1
            cur, size = carry, carried
        cur.append((n, s))
        size += len(s) + 1
    if cur:
        out.append((cur[0][0], " ".join(x for _, x in cur)))
    return [(n, c) for n, c in out if len(c) > 120]


def is_references(chunk: str) -> bool:
    return len(_CITATION.findall(chunk)) >= 3


def chapter_for(page: int, toc: list[dict]) -> str:
    title = ""
    for ch in toc:
        if page >= ch["page"]:
            title = f"ch. {ch['n']} {ch['title']}"
    return title


def main() -> None:
    import chromadb

    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="files or folders")
    ap.add_argument("--title", help="source title shown in answers (default: file name)")
    ap.add_argument("--pages", help="PDF pages to keep, e.g. 26-433 (skips front matter and index)")
    ap.add_argument("--page-offset", type=int, default=0, help="PDF page minus printed page number")
    ap.add_argument("--toc", help='JSON list of {"n", "title", "page"} with printed start pages')
    ap.add_argument("--reset", action="store_true", help="drop the collection first")
    ap.add_argument("--skip-existing", action="store_true", help="embed only chunks not yet in the index (resume)")
    args = ap.parse_args()

    pages = tuple(int(x) for x in args.pages.split("-")) if args.pages else None
    toc = json.loads(Path(args.toc).read_text()) if args.toc else []

    s = get_settings()
    client = chromadb.PersistentClient(path=str(s.chroma_dir), settings=chromadb.Settings(anonymized_telemetry=False))
    if args.reset:
        try:
            client.delete_collection(s.chroma_collection)
        except Exception:
            pass
    col = client.get_or_create_collection(
        s.chroma_collection,
        embedding_function=None,
        metadata={"hnsw:space": "cosine", "embedding_model": s.embedding_model, "dim": s.embedding_dim},
    )

    files: list[Path] = []
    for p in map(Path, args.paths):
        files += sorted(f for f in p.rglob("*") if f.suffix.lower() in {".txt", ".md", ".pdf"}) if p.is_dir() else [p]

    total = 0
    for path in files:
        title = args.title or path.stem
        parts = chunks(read_pages(path, pages))
        kept = [(n, c) for n, c in parts if not is_references(c)]
        if not kept:
            print(f"skip {path.name}: no text")
            continue
        printed = [n - args.page_offset for n, _ in kept]
        metas = []
        for i, pg in enumerate(printed):
            chapter = chapter_for(pg, toc)
            label = ", ".join(x for x in (title, chapter, f"p. {pg}") if x)
            metas.append(
                {"source": label, "title": title, "chapter": chapter, "page": pg, "file": path.name, "chunk": i}
            )
        texts = [c for _, c in kept]
        ids = [hashlib.sha1(f"{path.name}:{i}:{c[:50]}".encode()).hexdigest() for i, c in enumerate(texts)]
        if args.skip_existing:
            have = set(col.get(ids=ids, include=[])["ids"])
            todo = [i for i, x in enumerate(ids) if x not in have]
            print(f"{path.name}: {len(have)} chunks already indexed, {len(todo)} to embed")
            texts, ids, metas = [texts[i] for i in todo], [ids[i] for i in todo], [metas[i] for i in todo]
        for i in range(0, len(texts), 100):
            vecs = embed(texts[i : i + 100], task_type="RETRIEVAL_DOCUMENT")
            col.upsert(
                ids=ids[i : i + 100], documents=texts[i : i + 100], embeddings=vecs, metadatas=metas[i : i + 100]
            )
            print(f"  {path.name}: embedded {min(i + 100, len(texts))}/{len(texts)}", flush=True)
        total += len(texts)
        print(f"{path.name}: {len(texts)} chunks kept, {len(parts) - len(kept)} reference chunks dropped")
    print(f"done: {total} chunks -> {s.chroma_dir} ({col.count()} in collection)")


if __name__ == "__main__":
    main()
