export interface Counter {
  count: number;
}

export function reset(counter: Counter): void {
  counter.count = 0;
}
