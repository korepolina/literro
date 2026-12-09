from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional

import peewee as pw

from models import Author, RefType, Reference

_db = pw.SqliteDatabase(None, pragmas={
    "journal_mode": "wal",          
    "foreign_keys": 1,
    "synchronous": "normal",        
    "cache_size": -64 * 1024,       
})

class BaseModel(pw.Model):
    class Meta:
        database = _db

class ReferenceORM(BaseModel):
    class Meta:
        table_name = "references"

    ref_type    = pw.CharField(max_length=32, default="other")
    title       = pw.TextField(default="")
    authors_json = pw.TextField(default="[]")   
    editors_json = pw.TextField(default="[]")
    year        = pw.IntegerField(null=True)
    language    = pw.CharField(max_length=8, default="ru")

    journal     = pw.TextField(default="")
    volume      = pw.CharField(max_length=64, default="")
    issue       = pw.CharField(max_length=64, default="")
    pages       = pw.CharField(max_length=64, default="")
    publisher   = pw.TextField(default="")
    city        = pw.CharField(max_length=128, default="")
    edition     = pw.CharField(max_length=64, default="")
    series      = pw.TextField(default="")

    book_title        = pw.TextField(default="")
    conference_name   = pw.TextField(default="")
    conference_location = pw.CharField(max_length=256, default="")

    thesis_type = pw.CharField(max_length=32, default="")
    institution = pw.TextField(default="")

    url          = pw.TextField(default="")
    accessed_date = pw.DateTimeField(null=True)

    patent_number  = pw.CharField(max_length=64, default="")
    patent_country = pw.CharField(max_length=64, default="")

    doi      = pw.CharField(max_length=256, default="", index=True)
    isbn     = pw.CharField(max_length=32, default="")
    issn     = pw.CharField(max_length=32, default="")
    pmid     = pw.CharField(max_length=32, default="")
    arxiv_id = pw.CharField(max_length=64, default="")

    tags_json = pw.TextField(default="[]")   
    note      = pw.TextField(default="")
    abstract  = pw.TextField(default="")
    file_path = pw.TextField(default="")

    created_at = pw.DateTimeField(default=datetime.utcnow)
    updated_at = pw.DateTimeField(default=datetime.utcnow)
    synced_at  = pw.DateTimeField(null=True)
    is_deleted = pw.BooleanField(default=False)

class TagORM(BaseModel):
    class Meta:
        table_name = "tags"
        indexes = ((("tag", "reference"), True),)   

    tag       = pw.CharField(max_length=128, index=True)
    reference = pw.ForeignKeyField(ReferenceORM, backref="tag_rows",
                                   on_delete="CASCADE")

class QuoteORM(BaseModel):
    class Meta:
        table_name = "quotes"

    reference  = pw.ForeignKeyField(ReferenceORM, backref="quotes",
                                    on_delete="CASCADE")
    text       = pw.TextField()
    page       = pw.CharField(max_length=32, default="")
    comment    = pw.TextField(default="")
    created_at = pw.DateTimeField(default=datetime.utcnow)

def _authors_to_json(authors: list[Author]) -> str:
    return json.dumps(
        [{"last": a.last_name, "first": a.first_name,
          "middle": a.middle_name, "orcid": a.orcid}
         for a in authors],
        ensure_ascii=False,
    )

def _json_to_authors(s: str) -> list[Author]:
    data = json.loads(s or "[]")
    return [Author(last_name=d.get("last", ""),
                   first_name=d.get("first", ""),
                   middle_name=d.get("middle", ""),
                   orcid=d.get("orcid", ""))
            for d in data]

def _orm_to_ref(row: ReferenceORM) -> Reference:
    return Reference(
        id=row.id,
        ref_type=RefType(row.ref_type),
        title=row.title,
        authors=_json_to_authors(row.authors_json),
        editors=_json_to_authors(row.editors_json),
        year=row.year,
        language=row.language,
        journal=row.journal,
        volume=row.volume,
        issue=row.issue,
        pages=row.pages,
        publisher=row.publisher,
        city=row.city,
        edition=row.edition,
        series=row.series,
        book_title=row.book_title,
        conference_name=row.conference_name,
        conference_location=row.conference_location,
        thesis_type=row.thesis_type,
        institution=row.institution,
        url=row.url,
        accessed_date=row.accessed_date,
        patent_number=row.patent_number,
        patent_country=row.patent_country,
        doi=row.doi,
        isbn=row.isbn,
        issn=row.issn,
        pmid=row.pmid,
        arxiv_id=row.arxiv_id,
        tags=json.loads(row.tags_json or "[]"),
        note=row.note,
        abstract=row.abstract,
        file_path=row.file_path,
        created_at=row.created_at,
        updated_at=row.updated_at,
        synced_at=row.synced_at,
        is_deleted=row.is_deleted,
    )


def _ref_to_dict(ref: Reference) -> dict:
    return dict(
        ref_type=ref.ref_type.value,
        title=ref.title,
        authors_json=_authors_to_json(ref.authors),
        editors_json=_authors_to_json(ref.editors),
        year=ref.year,
        language=ref.language,
        journal=ref.journal,
        volume=ref.volume,
        issue=ref.issue,
        pages=ref.pages,
        publisher=ref.publisher,
        city=ref.city,
        edition=ref.edition,
        series=ref.series,
        book_title=ref.book_title,
        conference_name=ref.conference_name,
        conference_location=ref.conference_location,
        thesis_type=ref.thesis_type,
        institution=ref.institution,
        url=ref.url,
        accessed_date=ref.accessed_date,
        patent_number=ref.patent_number,
        patent_country=ref.patent_country,
        doi=ref.doi,
        isbn=ref.isbn,
        issn=ref.issn,
        pmid=ref.pmid,
        arxiv_id=ref.arxiv_id,
        tags_json=json.dumps(ref.tags, ensure_ascii=False),
        note=ref.note,
        abstract=ref.abstract,
        file_path=ref.file_path,
        is_deleted=ref.is_deleted,
        updated_at=datetime.utcnow(),
    )

_FTS_DDL = """
CREATE VIRTUAL TABLE IF NOT EXISTS refs_fts USING fts5(
    title,
    authors,
    abstract,
    note,
    tags,
    content='references',
    content_rowid='id'
);
"""

_FTS_TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS refs_ai AFTER INSERT ON "references" BEGIN
    INSERT INTO refs_fts(rowid, title, authors, abstract, note, tags)
    VALUES (new.id, new.title, new.authors_json, new.abstract, new.note, new.tags_json);
END;

CREATE TRIGGER IF NOT EXISTS refs_au AFTER UPDATE ON "references" BEGIN
    INSERT INTO refs_fts(refs_fts, rowid, title, authors, abstract, note, tags)
    VALUES ('delete', old.id, old.title, old.authors_json, old.abstract, old.note, old.tags_json);
    INSERT INTO refs_fts(rowid, title, authors, abstract, note, tags)
    VALUES (new.id, new.title, new.authors_json, new.abstract, new.note, new.tags_json);
END;

CREATE TRIGGER IF NOT EXISTS refs_ad AFTER DELETE ON "references" BEGIN
    INSERT INTO refs_fts(refs_fts, rowid, title, authors, abstract, note, tags)
    VALUES ('delete', old.id, old.title, old.authors_json, old.abstract, old.note, old.tags_json);
END;
"""

class Database:
    def __init__(self, path: str | Path = "literro.db"):
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._raw: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        _db.init(str(self.path))
        _db.connect(reuse_if_open=True)
        self._raw = sqlite3.connect(str(self.path))
        self._migrate()

    def close(self) -> None:
        if not _db.is_closed():
            _db.close()
        if self._raw:
            self._raw.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with _db.atomic():
            yield

    def _migrate(self) -> None:
        _db.create_tables([ReferenceORM, TagORM, QuoteORM], safe=True)
        cur = self._raw.cursor()
        cur.executescript(_FTS_DDL)
        cur.executescript(_FTS_TRIGGERS)
        self._raw.commit()

    def save(self, ref: Reference) -> Reference:
        data = _ref_to_dict(ref)
        with _db.atomic():
            if ref.id is None:
                data["created_at"] = datetime.utcnow()
                row = ReferenceORM.create(**data)
            else:
                ReferenceORM.update(**data).where(
                    ReferenceORM.id == ref.id
                ).execute()
                row = ReferenceORM.get_by_id(ref.id)

            TagORM.delete().where(TagORM.reference == row.id).execute()
            tags = json.loads(data["tags_json"])
            if tags:
                TagORM.insert_many(
                    [{"tag": t, "reference_id": row.id} for t in tags]
                ).execute()

        return _orm_to_ref(row)

    def get(self, ref_id: int) -> Optional[Reference]:
        try:
            return _orm_to_ref(ReferenceORM.get_by_id(ref_id))
        except ReferenceORM.DoesNotExist:
            return None

    def delete(self, ref_id: int, hard: bool = False) -> bool:

        try:
            row = ReferenceORM.get_by_id(ref_id)
        except ReferenceORM.DoesNotExist:
            return False
        if hard:
            row.delete_instance()
        else:
            row.is_deleted = True
            row.updated_at = datetime.utcnow()
            row.save()
        return True

    def all(self, include_deleted: bool = False) -> list[Reference]:
        query = ReferenceORM.select()
        if not include_deleted:
            query = query.where(ReferenceORM.is_deleted == False)
        return [_orm_to_ref(r) for r in query.order_by(ReferenceORM.updated_at.desc())]

    def by_type(self, ref_type: RefType) -> list[Reference]:
        return [_orm_to_ref(r) for r in
                ReferenceORM.select()
                .where(ReferenceORM.ref_type == ref_type.value,
                       ReferenceORM.is_deleted == False)
                .order_by(ReferenceORM.year.desc())]

    def by_tag(self, tag: str) -> list[Reference]:
        ids = (TagORM.select(TagORM.reference)
               .where(TagORM.tag == tag))
        return [_orm_to_ref(r) for r in
                ReferenceORM.select()
                .where(ReferenceORM.id.in_(ids),
                       ReferenceORM.is_deleted == False)]

    def by_year(self, year_from: int, year_to: int) -> list[Reference]:
        return [_orm_to_ref(r) for r in
                ReferenceORM.select()
                .where(ReferenceORM.year.between(year_from, year_to),
                       ReferenceORM.is_deleted == False)
                .order_by(ReferenceORM.year)]

    def changed_since(self, since: datetime) -> list[Reference]:
        return [_orm_to_ref(r) for r in
                ReferenceORM.select()
                .where(ReferenceORM.updated_at > since)]

    def all_tags(self) -> list[str]:
        rows = (TagORM.select(TagORM.tag)
                .join(ReferenceORM)
                .where(ReferenceORM.is_deleted == False)
                .group_by(TagORM.tag)
                .order_by(TagORM.tag))
        return [r.tag for r in rows]

    def search(self, query: str, limit: int = 50) -> list[Reference]:
        if not query.strip():
            return self.all()

        cur = self._raw.cursor()
        cur.execute(
            """
            SELECT r.id FROM "references" r
            JOIN refs_fts f ON f.rowid = r.id
            WHERE refs_fts MATCH ?
              AND r.is_deleted = 0
            ORDER BY rank
            LIMIT ?
            """,
            (query, limit),
        )
        ids = [row[0] for row in cur.fetchall()]
        if not ids:
            return []

        rows = ReferenceORM.select().where(ReferenceORM.id.in_(ids))
        by_id = {r.id: r for r in rows}
        return [_orm_to_ref(by_id[i]) for i in ids if i in by_id]

    def stats(self) -> dict:
        total = ReferenceORM.select().where(ReferenceORM.is_deleted == False).count()
        by_type = {}
        for rt in RefType:
            n = (ReferenceORM.select()
                 .where(ReferenceORM.ref_type == rt.value,
                        ReferenceORM.is_deleted == False)
                 .count())
            if n:
                by_type[rt.value] = n
        return {"total": total, "by_type": by_type, "tags": len(self.all_tags())}

    def add_quote(self, ref_id, text, page="", comment=""):
        return QuoteORM.create(reference=ref_id, text=text,
                               page=page, comment=comment).id

    def quotes(self, ref_id):
        return list(QuoteORM.select()
                    .where(QuoteORM.reference == ref_id)
                    .order_by(QuoteORM.created_at))

    def update_quote(self, quote_id, text, page, comment):
        QuoteORM.update(text=text, page=page, comment=comment) \
            .where(QuoteORM.id == quote_id).execute()

    def delete_quote(self, quote_id):
        QuoteORM.delete().where(QuoteORM.id == quote_id).execute()

    def upsert(self, ref: Reference) -> Reference:
        if ref.id is not None and ReferenceORM.get_or_none(ReferenceORM.id == ref.id) is None:
            data = _ref_to_dict(ref)
            data["created_at"] = datetime.utcnow()
            with _db.atomic():
                row = ReferenceORM.create(id=ref.id, **data)
                tags = json.loads(data["tags_json"])
                if tags:
                    TagORM.insert_many(
                        [{"tag": t, "reference_id": row.id} for t in tags]
                    ).execute()
            return _orm_to_ref(row)
        return self.save(ref)