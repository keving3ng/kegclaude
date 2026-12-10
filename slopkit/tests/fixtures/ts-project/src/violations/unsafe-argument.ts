function half(value: number): number {
  return value / 2;
}

export function halfOfParsed(text: string): number {
  return half(JSON.parse(text));
}
