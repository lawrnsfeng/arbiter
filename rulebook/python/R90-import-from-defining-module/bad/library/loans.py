from datetime import date, timedelta

from library.catalog import Book, find  # expect: R90


def lend(shelf: dict[str, Book], isbn: str, today: date) -> tuple[Book, date] | None:
    book: Book | None = find(shelf, isbn)
    return None if book is None else (book, today + timedelta(days=21))
