export function parseOrZero(text: string): number {
  try {
    return Number.parseInt(text, 10);
  } catch {
    return 0;
  }
}
