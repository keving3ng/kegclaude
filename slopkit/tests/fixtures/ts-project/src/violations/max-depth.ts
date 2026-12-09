export function countPositivePairs(rows: number[][]): number {
  let count = 0;
  for (const row of rows) {
    for (const value of row) {
      if (value > 0) {
        count += 1;
      }
    }
  }
  return count;
}
