import library.catalog as catalog

from library.loans import Book  # expect: R90

from .catalog import Loan as Lending  # expect: R90


def receipt(loan: Lending) -> str:
    return loan.book.title


def placeholder() -> Book:
    return catalog.Book("0000000000000", "untitled")  # expect-llm: R90
