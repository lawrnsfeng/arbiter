from datetime import date, timedelta

from library.catalog import Volume, find
from library.models import Book


def lend(shelf: dict[str, Book], isbn: str, today: date) -> tuple[Volume, date] | None:
    book: Book | None = find(shelf, isbn)
    return None if book is None else (book, today + timedelta(days=21))
