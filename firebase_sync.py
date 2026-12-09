import sys
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore

from models import Reference, Author, RefType

_initialized = False


def resource_path(relative_path):
    try:
        base_path = Path(sys._MEIPASS)
    except Exception:
        base_path = Path(__file__).parent

    return base_path / relative_path


def init_firebase():
    global _initialized

    if _initialized:
        return

    key_path = resource_path("firebase_key.json")

    cred = credentials.Certificate(str(key_path))

    firebase_admin.initialize_app(cred)

    _initialized = True


def get_cloud_db():
    init_firebase()
    return firestore.client()


def reference_to_dict(ref: Reference) -> dict:
    return {
        "title": ref.title,
        "ref_type": (
            ref.ref_type.value
            if hasattr(ref.ref_type, "value")
            else str(ref.ref_type)
        ),
        "year": ref.year,
        "language": ref.language,
        "journal": ref.journal,
        "volume": ref.volume,
        "issue": ref.issue,
        "pages": ref.pages,
        "publisher": ref.publisher,
        "city": ref.city,
        "doi": ref.doi,
        "isbn": ref.isbn,
        "url": ref.url,
        "accessed_date": ref.accessed_date,
        "abstract": ref.abstract,
        "note": ref.note,
        "tags": ref.tags,
        "file_path": ref.file_path,
        "authors": [
            {
                "last_name": a.last_name,
                "first_name": a.first_name,
                "middle_name": a.middle_name,
                "orcid": a.orcid,
            }
            for a in ref.authors
        ],
        "is_deleted": ref.is_deleted,
    }


def dict_to_reference(data: dict) -> Reference:
    ref = Reference()

    ref.title = data.get("title", "")
    ref.ref_type = RefType(data.get("ref_type", "other"))
    ref.year = data.get("year")
    ref.language = data.get("language", "ru")
    ref.journal = data.get("journal", "")
    ref.volume = data.get("volume", "")
    ref.issue = data.get("issue", "")
    ref.pages = data.get("pages", "")
    ref.publisher = data.get("publisher", "")
    ref.city = data.get("city", "")
    ref.doi = data.get("doi", "")
    ref.isbn = data.get("isbn", "")
    ref.url = data.get("url", "")
    ref.accessed_date = data.get("accessed_date")
    ref.abstract = data.get("abstract", "")
    ref.note = data.get("note", "")
    ref.tags = data.get("tags", [])
    ref.file_path = data.get("file_path", "")
    ref.is_deleted = data.get("is_deleted", False)

    ref.authors = [
        Author(
            last_name=a.get("last_name", ""),
            first_name=a.get("first_name", ""),
            middle_name=a.get("middle_name", ""),
            orcid=a.get("orcid", ""),
        )
        for a in data.get("authors", [])
    ]
    return ref


def download_from_cloud(db):
    cloud_db = get_cloud_db()
    count = 0

    for doc in cloud_db.collection("references").stream():
        ref = dict_to_reference(doc.to_dict())
        ref.id = int(doc.id)

        local = db.get(ref.id)
        if local and local.file_path:
            ref.file_path = local.file_path

        db.upsert(ref)
        count += 1

    return count


def upload_to_cloud(db):
    cloud_db = get_cloud_db()
    refs = db.all(include_deleted=True)

    for ref in refs:
        cloud_db.collection("references").document(
            str(ref.id)
        ).set(reference_to_dict(ref))

    return len(refs)