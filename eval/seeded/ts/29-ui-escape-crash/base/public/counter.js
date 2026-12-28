/** A tally with undo: every change records the value it replaced. */
export class Counter {
  value = 0;
  #history = [];

  inc() {
    this.#set(this.value + 1);
  }

  dec() {
    this.#set(this.value - 1);
  }

  undo() {
    if (this.#history.length) this.value = this.#history.pop();
  }

  #set(v) {
    this.#history.push(this.value);
    this.value = v;
  }
}
