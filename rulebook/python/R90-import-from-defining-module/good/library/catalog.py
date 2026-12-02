from library.models import Book

Volume = Book  # a name this module defines, so importing it from here is not a hop


def find(shelf: dict[str, Book], isbn: str) -> Book | None:
    return shelf.get(isbn)
