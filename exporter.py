import re
from datetime import datetime
from pathlib import Path
from typing import Iterable

from models import Reference, RefType

SEP = ". – "
CYRILLIC = re.compile(r"[а-яёА-ЯЁ]")

LABELS = {
    "ru": dict(vol="Т.", issue="№", pages="С.", pp="с", etal="[и др.]"),
    "en": dict(vol="Vol.", issue="No.", pages="P.", pp="p", etal="[et al.]"),
}


def _lang(ref: Reference) -> str:
    return "ru" if CYRILLIC.search(ref.title or "") else "en"


def _dash(s: str) -> str:
    return re.sub(r"\s*[-–—]+\s*", "–", s.strip())


def _initials(first: str, middle: str) -> str:
    letters = []
    for part in f"{first} {middle}".replace(".", " ").split():
        letters.append(part[0].upper() + ".")
    return " ".join(letters)


def _author(a) -> str:
    ini = _initials(a.first_name, a.middle_name)
    return f"{a.last_name} {ini}".strip()


def format_authors(ref: Reference, lang: str, max_authors: int = 3) -> str:
    if not ref.authors:
        return ""
    result = ", ".join(_author(a) for a in ref.authors[:max_authors])
    if len(ref.authors) > max_authors:
        result += " " + LABELS[lang]["etal"]
    elif not result.endswith("."):
        result += "."
    return result


def _head(ref: Reference, lang: str) -> str:
    title = ref.title.strip().rstrip(".")
    return f"{format_authors(ref, lang)} {title}".strip()


def _doi_url(doi: str) -> str:
    doi = doi.strip()
    return doi if doi.lower().startswith("http") else f"https://doi.org/{doi}"


def _join(head: str, areas: list[str]) -> str:
    areas = [a for a in areas if a]
    text = head.rstrip(".") + (SEP + SEP.join(areas) if areas else "")
    return text if text.endswith(".") else text + "."


def format_article(ref: Reference) -> str:
    lang = _lang(ref)
    L = LABELS[lang]

    head = _head(ref, lang)
    if ref.journal:
        head += f" // {ref.journal.strip().rstrip('.')}"

    vol_issue = ", ".join(x for x in (
        f"{L['vol']} {ref.volume}" if ref.volume else "",
        f"{L['issue']} {ref.issue}" if ref.issue else "",
    ) if x)

    return _join(head, [
        str(ref.year or ""),
        vol_issue,
        f"{L['pages']} {_dash(ref.pages)}" if ref.pages else "",
        f"DOI: {_doi_url(ref.doi)}" if ref.doi else "",
    ])


def format_book(ref: Reference) -> str:
    lang = _lang(ref)
    L = LABELS[lang]

    place = " : ".join(x for x in (ref.city, ref.publisher) if x)
    if ref.year:
        place = f"{place}, {ref.year}" if place else str(ref.year)

    return _join(_head(ref, lang), [
        place,
        f"{_dash(ref.pages)} {L['pp']}" if ref.pages else "",
        f"ISBN {ref.isbn}" if ref.isbn else "",
    ])


def format_website(ref: Reference) -> str:
    lang = _lang(ref)
    head = _head(ref, lang)

    if ref.journal:
        head += f" // {ref.journal.strip().rstrip('.')}"
    else:
        head += " [Электронный ресурс]"

    date = ref.accessed_date or datetime.now()
    url = f"URL: {ref.url} (дата обращения: {date:%d.%m.%Y})" if ref.url else ""

    return _join(head, [str(ref.year or ""), url])


def format_other(ref: Reference) -> str:
    text = format_book(ref)
    if ref.url:
        text = text.rstrip(".") + f"{SEP}URL: {ref.url}."
    return text


def format_reference(ref: Reference) -> str:
    ref_type = ref.ref_type
    if isinstance(ref_type, str):
        try:
            ref_type = RefType(ref_type)
        except ValueError:
            ref_type = RefType.OTHER

    if ref_type == RefType.ARTICLE:
        return format_article(ref)
    if ref_type == RefType.BOOK:
        return format_book(ref)
    if ref_type == RefType.WEBSITE:
        return format_website(ref)
    return format_other(ref)


def _sort_key(ref: Reference):
    key = (ref.authors[0].last_name if ref.authors else ref.title).strip().lower()
    return (key[:1].isascii(), key)


def export_txt(refs: Iterable[Reference], path: str | Path, sort: bool = True) -> Path:
    path = Path(path)
    refs = sorted(refs, key=_sort_key) if sort else list(refs)
    lines = [f"{i}. {format_reference(r)}" for i, r in enumerate(refs, start=1)]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path