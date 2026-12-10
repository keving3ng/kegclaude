export function sign(value: number): string {
  return value < 0 ? "negative" : value > 0 ? "positive" : "zero";
}
