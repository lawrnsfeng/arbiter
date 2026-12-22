import pytest

from wallet.account import Account, InsufficientFunds


def test_withdraw_reduces_balance():
    a = Account(500)
    a.withdraw(200)
    assert a.balance_cents == 300


def test_withdraw_more_than_balance_raises():
    a = Account(100)
    with pytest.raises(InsufficientFunds):
        a.withdraw(101)
    assert a.balance_cents == 100


def test_withdraw_zero_raises():
    with pytest.raises(ValueError):
        Account(100).withdraw(0)
