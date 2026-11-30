from library import Loan
from library.catalog import find

from .models import Book


def receipt(loan: Loan) -> str:
    return loan.book.title


def on_shelf(shelf: dict[str, Book], isbn: str) -> bool:
    return find(shelf, isbn) is not None
