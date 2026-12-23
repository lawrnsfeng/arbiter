import { type Note, parse, serialize } from "./codec.ts";
import { exists, indexAdd, indexNames, readRaw, writeRaw } from "./store.ts";

export type { Note };

/** Notes kept as JSON blobs in a string map, with an index of names. */
export function save(disk: Map<string, string>, name: string, note: Note): void {
  writeRaw(disk, name, serialize(note));
  indexAdd(disk, name);
}

export function load(disk: Map<string, string>, name: string): Note | undefined {
  return exists(disk, name) ? parse(readRaw(disk, name)) : undefined;
}

export function names(disk: Map<string, string>): string[] {
  return indexNames(disk);
}
