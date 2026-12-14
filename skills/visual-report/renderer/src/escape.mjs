const MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

/** Escape for HTML text and attribute values (also safe inside SVG). */
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => MAP[c]);

/** Only http(s), in-page anchors and relative .html links survive; anything else is rendered as text. */
export function safeUrl(u) {
  const s = String(u ?? '').trim();
  if (/^https?:\/\/[^\s]+$/i.test(s)) return s;
  if (/^#[\w-]+$/.test(s)) return s;
  if (/^(?!\/\/)[\w./-]+\.html(#[\w-]+)?$/.test(s) && !s.includes('..')) return s;
  return null;
}
