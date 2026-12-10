async function save(text: string): Promise<string> {
  return Promise.resolve(text);
}

export function start(text: string): void {
  save(text);
}
