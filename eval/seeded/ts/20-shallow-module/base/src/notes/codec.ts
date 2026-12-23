export type Note = Record<string, unknown>;

export function parse(raw: string): Note {
  return JSON.parse(raw) as Note;
}

export function serialize(note: Note): string {
  return JSON.stringify(note, null, 2);
}
