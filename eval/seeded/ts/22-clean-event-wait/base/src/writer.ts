/** Buffers lines and hands them to `sink` in batches of up to `batch`. */
export class BatchWriter {
  private pending: string[] = [];
  private readonly sink: (lines: string[]) => void;
  private readonly batch: number;

  constructor(sink: (lines: string[]) => void, batch = 100) {
    this.sink = sink;
    this.batch = batch;
  }

  write(line: string): void {
    this.pending.push(line);
    if (this.pending.length >= this.batch) this.flush();
  }

  flush(): void {
    const out = this.pending;
    this.pending = [];
    if (out.length > 0) this.sink(out);
  }

  close(): void {
    this.flush();
  }
}
