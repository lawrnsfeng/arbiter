import { Timers } from "./timers.ts";

/** In-process job scheduler: jobs run in the order they become ready. */
export class Scheduler {
  private readonly ready: string[] = [];
  private readonly timers = new Timers();

  enqueue(name: string): void {
    this.ready.push(name);
  }

  /** Make `name` ready once the clock passed to `tick` reaches `at`. */
  after(at: number, name: string): void {
    this.timers.schedule(at, name);
  }

  tick(now: number): void {
    for (const name of this.timers.due(now)) this.enqueue(name);
  }

  next(): string | undefined {
    return this.ready.shift();
  }
}
