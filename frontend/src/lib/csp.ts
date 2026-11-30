/** Shared CSP base. The backend keeps a byte-identical copy for parity tests. */
export const CSP_BASE =
  "default-src 'self'; connect-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'wasm-unsafe-eval'; media-src 'self' blob:; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'self'; object-src 'none'";

export function buildCsp(nonce: string, development: boolean): string {
  const script = `script-src 'self' 'nonce-${nonce}' 'wasm-unsafe-eval'${
    development ? " 'unsafe-eval'" : ""
  }`;
  return CSP_BASE.replace(
    "script-src 'self' 'wasm-unsafe-eval'",
    script,
  );
}
