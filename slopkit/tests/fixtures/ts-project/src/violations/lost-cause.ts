export function parseOrFail(text: string): void {
  try {
    JSON.parse(text);
  } catch (error) {
    console.error(error);
    throw new Error("could not parse");
  }
}
