export function parseQuietly(text: string): void {
  try {
    JSON.parse(text);
  } catch {}
}
