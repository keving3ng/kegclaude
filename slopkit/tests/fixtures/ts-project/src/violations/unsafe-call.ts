export function runParsed(text: string): void {
  JSON.parse(text)();
}
