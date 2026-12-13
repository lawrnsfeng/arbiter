// bookingsBetween() as added by seeded case ts/04-date-range-boundary (the defect: `< to`).
export interface Booking { id: string; day: string; guests: number }

/** Bookings whose day falls between `from` and `to`, both days included. */
export function bookingsBetween(bookings: Booking[], from: string, to: string): Booking[] {
  return bookings.filter((b) => b.day >= from && b.day < to);
}
