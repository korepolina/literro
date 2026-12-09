from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class RefType(str, Enum):
    ARTICLE        = "article"
    BOOK           = "book"
    CHAPTER        = "chapter"
    CONFERENCE     = "conference"
    THESIS         = "thesis"
    WEBSITE        = "website"
    REPORT         = "report"
    PATENT         = "patent"
    OTHER          = "other"


@dataclass
class Author:
    last_name: str
    first_name: str = ""
    middle_name: str = ""
    orcid: str = ""

    def full_name(self, style: str = "last_first") -> str:
        if style == "last_first":
            initials = ""
            if self.first_name:
                initials += self.first_name[0].upper() + "."
            if self.middle_name:
                initials += self.middle_name[0].upper() + "."
            return f"{self.last_name} {initials}".strip()
        if style == "full":
            parts = [self.last_name, self.first_name, self.middle_name]
            return " ".join(p for p in parts if p)
        return f"{self.first_name} {self.last_name}".strip()

    @staticmethod
    def from_string(s: str) -> "Author":
        s = s.strip()
        if "," in s:
            last, rest = s.split(",", 1)
            parts = rest.strip().split()
        else:
            parts = s.split()
            if not parts:
                return Author(last_name=s)
            last = parts[-1]
            parts = parts[:-1]

        first = parts[0] if len(parts) > 0 else ""
        middle = parts[1] if len(parts) > 1 else ""
        return Author(last_name=last.strip(), first_name=first.strip(), middle_name=middle.strip())


@dataclass
class Reference:
    id: Optional[int]            = None
    ref_type: RefType            = RefType.OTHER

    title: str                   = ""
    authors: list[Author]        = field(default_factory=list)
    year: Optional[int]          = None
    language: str                = "ru"

    journal: str                 = ""
    volume: str                  = ""
    issue: str                   = ""
    pages: str                   = ""
    publisher: str               = ""
    city: str                    = ""
    edition: str                 = ""
    series: str                  = ""

    book_title: str              = ""
    editors: list[Author]        = field(default_factory=list)
    conference_name: str         = ""
    conference_location: str     = ""

    thesis_type: str             = ""
    institution: str             = ""

    url: str                     = ""
    accessed_date: Optional[datetime] = None

    patent_number: str           = ""
    patent_country: str          = ""

    doi: str                     = ""
    isbn: str                    = ""
    issn: str                    = ""
    pmid: str                    = ""
    arxiv_id: str                = ""

    tags: list[str]              = field(default_factory=list)
    note: str                    = ""
    abstract: str                = ""

    tags: list[str]              = field(default_factory=list)
    note: str                    = ""
    abstract: str                = ""
    file_path: str               = ""

    created_at: Optional[datetime]  = None
    updated_at: Optional[datetime]  = None
    synced_at: Optional[datetime]   = None
    is_deleted: bool                = False 

    def formatted_authors(self, style: str = "last_first", max_authors: int = 3) -> str:
        if not self.authors:
            return ""
        display = self.authors[:max_authors]
        names = [a.full_name(style) for a in display]
        result = " ; ".join(names)
        if len(self.authors) > max_authors:
            suffix = "и др." if self.language == "ru" else "et al."
            result += f" {suffix}"
        return result