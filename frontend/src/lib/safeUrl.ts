/**
 * Return an external URL only when it is an absolute http(s) URL.
 * Rejects control characters and leading/trailing whitespace so an encoded
 * scheme cannot be smuggled through browser URL normalisation.
 */
export function safeUrl(value: string | null | undefined): string | null {
  if (typeof value !== "string" || !value || value !== value.trim()) return null;
  if (/[\u0000-\u001f\u007f]/.test(value)) return null;
  try {
    const parsed = new URL(value);
    if (
      (parsed.protocol === "http:" || parsed.protocol === "https:") &&
      parsed.hostname
    ) {
      return value;
    }
  } catch {
    return null;
  }
  return null;
}
