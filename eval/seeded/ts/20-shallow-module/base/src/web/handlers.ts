import * as notes from "../notes/index.ts";

export function putNote(disk: Map<string, string>, name: string, body: notes.Note): number {
  notes.save(disk, name, body);
  return 204;
}

export function getNote(disk: Map<string, string>, name: string): [number, notes.Note] {
  const note = notes.load(disk, name);
  return note === undefined ? [404, {}] : [200, note];
}

export function listNotes(disk: Map<string, string>): [number, string[]] {
  return [200, notes.names(disk)];
}
