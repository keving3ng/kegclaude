export function readCount(text: string): number {
  const count: number = JSON.parse(text);
  return count;
}
