from pathlib import Path
from typing import Iterable
from datetime import datetime

from models import Reference, RefType

def format_authors(ref: Reference) -> str:
    if not ref.authors:
        return ""

    return ", ".join(
        a.full_name("last_first")
        for a in ref.authors
    )


def format_article(ref: Reference) -> str:
    authors = format_authors(ref)

    result = []

    if authors:
        result.append(authors)

    if ref.title:
        result.append(ref.title)

    journal_part = []

    if ref.journal:
        journal_part.append(f"// {ref.journal}")

    if ref.year:
        journal_part.append(str(ref.year))

    if ref.volume:
        journal_part.append(f"Т. {ref.volume}")

    if ref.issue:
        journal_part.append(f"№ {ref.issue}")

    if ref.pages:
        journal_part.append(f"С. {ref.pages}")

    if journal_part:
        result.append(" — ".join(journal_part))

    if ref.doi:
        result.append(f"DOI: {ref.doi}")

    return ". ".join(result) + "."


def format_book(ref: Reference) -> str:
    authors = format_authors(ref)

    result = []

    if authors:
        result.append(authors)

    if ref.title:
        result.append(ref.title)

    city_pub = []

    if ref.city:
        city_pub.append(ref.city)

    if ref.publisher:
        city_pub.append(ref.publisher)

    if city_pub:
        result.append(" : ".join(city_pub))

    if ref.year:
        result.append(str(ref.year))

    if ref.pages:
        result.append(f"{ref.pages} с.")

    if ref.isbn:
        result.append(f"ISBN {ref.isbn}")

    return " — ".join(result) + "."


def format_website(ref: Reference) -> str:
    result = []

    if ref.title:
        result.append(f"{ref.title} [Электронный ресурс]")

    if ref.url:
        result.append(f"URL: {ref.url}")

    if ref.accessed_date:
        date_str = ref.accessed_date.strftime("%d.%m.%Y")
    else:
        date_str = datetime.now().strftime("%d.%m.%Y")

    result.append(f"(дата обращения: {date_str})")

    return ". ".join(result) + "."


def format_reference(ref: Reference) -> str:
    ref_type = ref.ref_type

    if isinstance(ref_type, str):
        try:
            ref_type = RefType(ref_type)
        except ValueError:
            ref_type = RefType.OTHER

    if ref_type == RefType.ARTICLE:
        return format_article(ref)

    elif ref_type == RefType.BOOK:
        return format_book(ref)

    elif ref_type == RefType.WEBSITE:
        return format_website(ref)

    authors = format_authors(ref)

    parts = []

    if authors:
        parts.append(authors)

    if ref.title:
        parts.append(ref.title)

    if ref.year:
        parts.append(str(ref.year))

    return ". ".join(parts) + "."


def export_txt(
    refs: Iterable[Reference],
    path: str | Path
) -> Path:

    path = Path(path)

    lines = []

    for i, ref in enumerate(refs, start=1):
        lines.append(
            f"{i} {format_reference(ref)}"
        )

    path.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    return path