import re
from datetime import datetime
from pathlib import Path

import pymupdf
import requests

from models import Reference, RefType, Author

DOI_RE = re.compile(r'\b(10\.\d{4,9}/[^\s"<>]+)', re.I)
YEAR_RE = re.compile(r'\b(?:19|20)\d{2}\b')

CROSSREF_TYPES = {
    "journal-article": RefType.ARTICLE,
    "book": RefType.BOOK,
    "monograph": RefType.BOOK,
    "proceedings-article": RefType.CONFERENCE,
    "dissertation": RefType.THESIS,
    "report": RefType.REPORT,
}


def _read_pdf(path: str, max_pages: int = 2):
    doc = pymupdf.open(path)
    try:
        meta = doc.metadata or {}
        pages = min(max_pages, len(doc))
        text = "\n".join(doc[i].get_text() for i in range(pages))
        title_guess = _guess_title(doc[0]) if len(doc) else ""
    finally:
        doc.close()
    return meta, text, title_guess


def _guess_title(page) -> str:
    best, parts = 0.0, []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                t = span["text"].strip()
                if not t:
                    continue
                size = round(span["size"], 1)
                if size > best:
                    best, parts = size, [t]
                elif size == best:
                    parts.append(t)
    return " ".join(parts)


def _from_crossref(doi: str) -> Reference | None:
    try:
        r = requests.get(
            f"https://api.crossref.org/works/{doi}",
            headers={"User-Agent": "Literro/1.0 (mailto:your@email.com)"},
            timeout=10,
        )
        r.raise_for_status()
        m = r.json()["message"]
    except Exception:
        return None

    ref = Reference()
    ref.ref_type = CROSSREF_TYPES.get(m.get("type"), RefType.OTHER)
    ref.title = (m.get("title") or [""])[0]
    ref.journal = (m.get("container-title") or [""])[0]
    ref.volume = m.get("volume", "")
    ref.issue = m.get("issue", "")
    ref.pages = m.get("page", "")
    ref.publisher = m.get("publisher", "")
    ref.doi = doi

    parts = (m.get("issued", {}).get("date-parts") or [[None]])[0]
    ref.year = parts[0] if parts else None

    for a in m.get("author", []):
        given = (a.get("given") or "").split()
        ref.authors.append(Author(
            last_name=a.get("family", ""),
            first_name=given[0] if given else "",
            middle_name=given[1] if len(given) > 1 else "",
        ))
    return ref


def extract_metadata(path: str) -> Reference:
    meta, text, title_guess = _read_pdf(path)

    # 1. DOI -> Crossref
    haystack = f"{meta.get('subject', '')} {text}"
    m = DOI_RE.search(haystack)
    ref = None
    if m:
        doi = m.group(1).rstrip(".,;)")
        ref = _from_crossref(doi)

    if ref is None:
        ref = Reference(ref_type=RefType.ARTICLE)
        ref.title = (meta.get("title") or "").strip() or title_guess

        for name in (meta.get("author") or "").replace(";", ",").split(","):
            if name.strip():
                ref.authors.append(Author.from_string(name))

        years = [int(y) for y in YEAR_RE.findall(text)]
        years = [y for y in years if y <= datetime.now().year + 1]
        ref.year = max(set(years), key=years.count) if years else None

    ref.file_path = str(Path(path).resolve())
    return ref