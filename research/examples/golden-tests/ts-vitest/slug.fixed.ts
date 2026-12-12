// Contract: a slug holds only a-z, 0-9 and single hyphens, and never starts or ends with a hyphen.
export function slug(title: string): string {
  return title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}
