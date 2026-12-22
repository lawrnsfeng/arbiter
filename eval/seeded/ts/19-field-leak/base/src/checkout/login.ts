import type { Cart } from "../cart/cart.ts";

/** The cart a shopper keeps once signed in. */
export function cartAfterLogin(guest: Cart, user: Cart): Cart {
  return guest.count() === 0 ? user : guest;
}
