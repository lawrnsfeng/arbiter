// Four releases of one service that stores order totals in a shared key-value store.
// v1 is live. v2 changes the stored format in one step. prepare + activate is the
// same change split into a two-phase deployment (AWS Builders' Library, "Ensuring rollback
// safety during deployments"): first every server learns to read the new format, then
// servers start writing it.

export type Store = Map<string, string>;
type Stored = Record<string, unknown>; // parsed JSON, checked by each reader
export interface Version {
  name: string;
  write(store: Store, id: string, cents: number): void;
  read(store: Store, id: string): number;
}

const readV1 = (raw: Stored): number => {
  if (typeof raw.total !== "number") throw new Error(`cannot parse ${JSON.stringify(raw)}`);
  return Math.round(raw.total * 100);
};
const readV2 = (raw: Stored): number => {
  if (raw.v !== 2 || typeof raw.cents !== "number") throw new Error(`cannot parse ${JSON.stringify(raw)}`);
  return raw.cents;
};
const readEither = (raw: Stored): number => (raw.v === 2 ? readV2(raw) : readV1(raw));

export const v1: Version = {
  name: "v1",
  write: (s, id, c) => void s.set(id, JSON.stringify({ total: c / 100 })),
  read: (s, id) => readV1(JSON.parse(s.get(id)!)),
};

// One-step change: writes and reads only the new format.
export const v2: Version = {
  name: "v2",
  write: (s, id, c) => void s.set(id, JSON.stringify({ v: 2, cents: c })),
  read: (s, id) => readV2(JSON.parse(s.get(id)!)),
};

// Phase 1 (prepare): reads both formats, still writes the old one.
export const prepare: Version = { name: "prepare", write: v1.write, read: (s, id) => readEither(JSON.parse(s.get(id)!)) };

// Phase 2 (activate): reads both formats, writes the new one.
export const activate: Version = { name: "activate", write: v2.write, read: prepare.read };
