"""
test_db.py — тесты слоя базы данных.
Запуск: python test_db.py
"""

import sys
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

# Добавляем core/ в путь
sys.path.insert(0, str(Path(__file__).parent / "core"))

from models import Author, RefType, Reference
from db import Database

# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

def make_article(**kwargs) -> Reference:
    ref = Reference(
        ref_type=RefType.ARTICLE,
        title="Машинное обучение в медицине",
        year=2022,
        journal="Искусственный интеллект",
        volume="5",
        issue="2",
        pages="10-25",
        doi="10.1234/ai.2022.001",
        language="ru",
    )
    ref.authors = [
        Author("Иванов", "Иван", "Иванович"),
        Author("Петрова", "Мария", "Сергеевна"),
    ]
    ref.tags = ["ML", "медицина", "обзор"]
    ref.abstract = "Обзор применения методов машинного обучения в медицинской диагностике."
    for k, v in kwargs.items():
        setattr(ref, k, v)
    return ref


def make_book(**kwargs) -> Reference:
    ref = Reference(
        ref_type=RefType.BOOK,
        title="Глубокое обучение",
        year=2019,
        publisher="БХВ-Петербург",
        city="СПб.",
        isbn="978-5-9775-4162-0",
        language="ru",
    )
    ref.authors = [Author("Гудфеллоу", "Ян"), Author("Бенджио", "Йошуа")]
    ref.tags = ["deep learning", "нейросети"]
    for k, v in kwargs.items():
        setattr(ref, k, v)
    return ref


def run(name: str, fn):
    try:
        fn()
        print(f"  ✓ {name}")
    except AssertionError as e:
        print(f"  ✗ {name}: {e}")
        raise


# ---------------------------------------------------------------------------
# Группы тестов
# ---------------------------------------------------------------------------

def test_create_and_get(db: Database):
    ref = make_article()
    saved = db.save(ref)
    assert saved.id is not None, "id должен быть присвоен"
    assert saved.title == ref.title

    fetched = db.get(saved.id)
    assert fetched is not None, "запись должна находиться по id"
    assert fetched.title == ref.title
    assert len(fetched.authors) == 2
    assert fetched.authors[0].last_name == "Иванов"
    assert fetched.authors[0].middle_name == "Иванович"
    assert fetched.tags == ["ML", "медицина", "обзор"]
    assert fetched.doi == "10.1234/ai.2022.001"


def test_update(db: Database):
    ref = db.save(make_article())
    ref.title = "Обновлённый заголовок"
    ref.year = 2023
    ref.authors.append(Author("Сидоров", "П"))

    updated = db.save(ref)
    assert updated.title == "Обновлённый заголовок"
    assert updated.year == 2023
    assert len(updated.authors) == 3


def test_soft_delete(db: Database):
    ref = db.save(make_article())
    rid = ref.id

    ok = db.delete(rid, hard=False)
    assert ok, "delete должен вернуть True"

    # Не должна появляться в обычной выборке
    assert db.get(rid).is_deleted is True
    assert all(r.id != rid for r in db.all())

    # Но видна при include_deleted=True
    all_incl = db.all(include_deleted=True)
    assert any(r.id == rid for r in all_incl)


def test_hard_delete(db: Database):
    ref = db.save(make_article())
    rid = ref.id
    db.delete(rid, hard=True)
    assert db.get(rid) is None


def test_by_type(db: Database):
    db.save(make_article())
    db.save(make_article(title="Другая статья"))
    db.save(make_book())

    articles = db.by_type(RefType.ARTICLE)
    books    = db.by_type(RefType.BOOK)
    assert len(articles) >= 2
    assert len(books) >= 1
    assert all(r.ref_type == RefType.ARTICLE for r in articles)


def test_by_tag(db: Database):
    db.save(make_article())                           # теги: ML, медицина, обзор
    db.save(make_article(title="Без ML", tags=["медицина"]))
    db.save(make_book())                              # теги: deep learning, нейросети

    ml_refs = db.by_tag("ML")
    assert all("ML" in r.tags for r in ml_refs)

    med_refs = db.by_tag("медицина")
    assert len(med_refs) >= 2


def test_by_year(db: Database):
    db.save(make_article(year=2018))
    db.save(make_article(year=2020))
    db.save(make_article(year=2023))

    refs = db.by_year(2019, 2021)
    assert all(2019 <= r.year <= 2021 for r in refs)
    assert any(r.year == 2020 for r in refs)


def test_all_tags(db: Database):
    db.save(make_article())
    db.save(make_book())
    tags = db.all_tags()
    assert "ML" in tags
    assert "медицина" in tags
    assert "deep learning" in tags
    # Теги отсортированы
    assert tags == sorted(tags)


def test_fts_basic(db: Database):
    db.save(make_article(title="Нейросети в диагностике рака"))
    db.save(make_article(title="Квантовые вычисления"))
    db.save(make_book(title="Основы компьютерного зрения"))

    results = db.search("нейросети")
    assert any("Нейросети" in r.title for r in results)
    assert not any("Квантовые" in r.title for r in results)


def test_fts_in_abstract(db: Database):
    ref = make_article(abstract="Рассматриваются методы трансформеров в обработке текста.")
    db.save(ref)
    results = db.search("трансформеров")
    assert len(results) > 0


def test_fts_in_note(db: Database):
    ref = make_article(note="Важная работа для третьей главы диплома")
    db.save(ref)
    results = db.search("диплом*")
    assert len(results) > 0


def test_fts_empty_query(db: Database):
    db.save(make_article())
    results = db.search("")
    assert len(results) > 0  # Пустой запрос → все записи


def test_changed_since(db: Database):
    past = datetime.utcnow() - timedelta(seconds=1)
    db.save(make_article(title="Свежая запись"))

    changed = db.changed_since(past)
    assert len(changed) >= 1
    assert any(r.title == "Свежая запись" for r in changed)


def test_stats(db: Database):
    db.save(make_article())
    db.save(make_article())
    db.save(make_book())

    s = db.stats()
    assert s["total"] >= 3
    assert s["by_type"].get("article", 0) >= 2
    assert s["by_type"].get("book", 0) >= 1
    assert s["tags"] > 0


def test_author_formatting():
    a = Author("Иванов", "Иван", "Иванович")
    assert a.full_name("last_first") == "Иванов И.И."
    assert a.full_name("full")       == "Иванов Иван Иванович"
    assert a.full_name("first_last") == "Иван Иванов"

    b = Author.from_string("Петрова, Мария")
    assert b.last_name  == "Петрова"
    assert b.first_name == "Мария"

    c = Author.from_string("Ivan Ivanov")
    assert c.last_name  == "Ivanov"
    assert c.first_name == "Ivan"


def test_formatted_authors():
    ref = make_article()
    # 2 автора — оба показаны
    s = ref.formatted_authors()
    assert "Иванов" in s
    assert "Петрова" in s

    # 4 автора → 3 + "и др."
    ref.authors = [Author(f"Автор{i}") for i in range(4)]
    s = ref.formatted_authors(max_authors=3)
    assert "и др." in s


def test_transaction_rollback(db: Database):
    count_before = len(db.all())
    try:
        with db.transaction():
            db.save(make_article(title="Запись внутри транзакции"))
            raise RuntimeError("Симуляция ошибки")
    except RuntimeError:
        pass
    count_after = len(db.all())
    assert count_after == count_before, "Откат транзакции не сработал"


# ---------------------------------------------------------------------------
# Запуск
# ---------------------------------------------------------------------------

def main():
    print("=" * 50)
    print("Тесты базы данных Literro")
    print("=" * 50)

    # --- Тесты моделей (без БД) ---
    print("\n[models.py]")
    run("Author.full_name() — все стили",   test_author_formatting)
    run("Reference.formatted_authors()",    test_formatted_authors)

    # --- Тесты БД (каждый в свежей in-memory БД) ---
    print("\n[db.py — CRUD]")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    try:
        groups = [
            ("Создание и получение записи",  test_create_and_get),
            ("Обновление записи",            test_update),
            ("Мягкое удаление",             test_soft_delete),
            ("Физическое удаление",          test_hard_delete),
            ("Фильтр по типу",              test_by_type),
            ("Фильтр по тегу",              test_by_tag),
            ("Фильтр по году",              test_by_year),
            ("Список всех тегов",           test_all_tags),
        ]
        for name, fn in groups:
            db = Database(db_path)
        db.connect()
        try:
            run(name, lambda f=fn, d=db: f(d))
        finally:
            db.close()
            if Path(db_path).exists():
                os.unlink(db_path)

        print("\n[db.py — Полнотекстовый поиск FTS5]")
        fts_groups = [
            ("Поиск по заголовку",           test_fts_basic),
            ("Поиск по аннотации",           test_fts_in_abstract),
            ("Поиск по заметке + prefix*",   test_fts_in_note),
            ("Пустой запрос → все записи",   test_fts_empty_query),
        ]
        for name, fn in fts_groups:
            db = Database(db_path)
            db.connect()
            try:
                run(name, lambda f=fn, d=db: f(d))
            finally:
                db.close()
                if Path(db_path).exists():
                    os.unlink(db_path)

        print("\n[db.py — Синхронизация и прочее]")
        misc_groups = [
            ("changed_since() для синхронизации", test_changed_since),
            ("Статистика по типам и тегам",        test_stats),
            ("Откат транзакции при ошибке",         test_transaction_rollback),
        ]
        for name, fn in misc_groups:
            db = Database(db_path)
        db.connect()
        try:
            run(name, lambda f=fn, d=db: f(d))
        finally:
            db.close()
            if Path(db_path).exists():
                os.unlink(db_path)

    finally:
        if Path(db_path).exists():
            os.unlink(db_path)

    print("\n✓ Все тесты пройдены\n")


if __name__ == "__main__":
    main()