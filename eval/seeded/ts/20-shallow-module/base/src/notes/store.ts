const PREFIX = "notes/";
const INDEX = "index";

export function exists(disk: Map<string, string>, name: string): boolean {
  return disk.has(PREFIX + name);
}

export function readRaw(disk: Map<string, string>, name: string): string {
  const raw = disk.get(PREFIX + name);
  if (raw === undefined) throw new Error(`no note ${name}`);
  return raw;
}

export function writeRaw(disk: Map<string, string>, name: string, raw: string): void {
  disk.set(PREFIX + name, raw);
}

export function deleteRaw(disk: Map<string, string>, name: string): void {
  disk.delete(PREFIX + name);
}

export function indexNames(disk: Map<string, string>): string[] {
  return (disk.get(INDEX) ?? "").split("\n").filter(Boolean);
}

export function indexAdd(disk: Map<string, string>, name: string): void {
  const names = new Set((disk.get(INDEX) ?? "").split("\n").filter(Boolean));
  disk.set(INDEX, [...names.add(name)].sort().join("\n"));
}

export function indexRemove(disk: Map<string, string>, name: string): void {
  const names = (disk.get(INDEX) ?? "").split("\n").filter((n) => n && n !== name);
  disk.set(INDEX, names.join("\n"));
}
