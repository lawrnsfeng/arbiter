from library.models import Book, Loan


def find(shelf: dict[str, Book], isbn: str) -> Book | None:
    return shelf.get(isbn)


def overdue(loans: list[Loan], today) -> list[Loan]:
    return [loan for loan in loans if loan.due < today]
