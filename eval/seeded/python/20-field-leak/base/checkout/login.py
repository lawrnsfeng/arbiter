from cart.model import Cart


def cart_after_login(guest: Cart, user: Cart) -> Cart:
    """The cart a shopper keeps once signed in."""
    return user if guest.count() == 0 else guest
