// In-memory cache (docs/designs/cache.md).
export class Store<V> {
  private readonly d = new Map<string, V>();
  readonly maxEntries: number;
  constructor(maxEntries = 128) {
    this.maxEntries = maxEntries;
  }

  get(key: string): V | undefined {
    if (!this.d.has(key)) return undefined;
    const v = this.d.get(key) as V;
    this.d.delete(key);
    this.d.set(key, v);
    return v;
  }

  put(key: string, value: V): void {
    this.d.delete(key);
    this.d.set(key, value);
    if (this.d.size > this.maxEntries) {
      const oldest = this.d.keys().next().value as string;
      this.d.delete(oldest);
    }
  }
}
