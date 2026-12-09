async function save(text: string): Promise<void> {
  await Promise.resolve(text);
}

export function saveAll(items: string[]): void {
  items.forEach(async (item) => {
    await save(item);
  });
}
