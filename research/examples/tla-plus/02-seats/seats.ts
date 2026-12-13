// Seats.book() in TypeScript: the same check-then-act across await. FIXED=1 chains calls through one promise.
class Seats {
  left = 1;
  private tail: Promise<void> = Promise.resolve();

  private async charge(): Promise<void> {
    await Promise.resolve(); // the payment call: another book() may run here
  }

  private async bookOnce(): Promise<void> {
    if (this.left === 0) throw new Error("sold out");
    await this.charge();
    this.left -= 1;
  }

  book(): Promise<void> {
    if (process.env.FIXED !== "1") return this.bookOnce();
    const run = this.tail.then(() => this.bookOnce());
    this.tail = run.catch(() => undefined);
    return run;
  }
}

const s = new Seats();
const results = await Promise.allSettled([s.book(), s.book()]);
console.log("results:", results.map((r) => (r.status === "fulfilled" ? "ok" : r.reason.message)));
console.log("left:", s.left);
if (s.left < 0) {
  console.error("NeverOversold violated");
  process.exit(1);
}
