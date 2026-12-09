export function logTriples(items: string[]): void {
  items.forEach((first) => {
    items.forEach((second) => {
      items.forEach((third) => {
        console.log(first, second, third);
      });
    });
  });
}
