"""Prepaid wallet accounts. Balances are integer cents and never go negative."""


class InsufficientFunds(ValueError):
    """The withdrawal is larger than the balance."""


class Account:
    def __init__(self, balance_cents: int = 0) -> None:
        self.balance_cents = balance_cents

    def deposit(self, cents: int) -> None:
        if cents <= 0:
            raise ValueError("amount must be positive")
        self.balance_cents += cents

    def withdraw(self, cents: int) -> None:
        """Take `cents` out; raise InsufficientFunds rather than overdraw."""
        if cents <= 0:
            raise ValueError("amount must be positive")
        if cents > self.balance_cents:
            raise InsufficientFunds(f"balance {self.balance_cents} < {cents}")
        self.balance_cents -= cents
