/** Names waiting for a deadline, earliest first. */
export class Timers {
  private readonly waiting: { at: number; name: string }[] = [];

  schedule(at: number, name: string): void {
    this.waiting.push({ at, name });
    this.waiting.sort((a, b) => a.at - b.at);
  }

  due(now: number): string[] {
    const out: string[] = [];
    while (this.waiting.length > 0 && this.waiting[0]!.at <= now) out.push(this.waiting.shift()!.name);
    return out;
  }
}
