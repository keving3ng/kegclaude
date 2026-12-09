import { GREETING } from "../local";

export function greet(name: string): string {
  return `${GREETING}, ${name}`;
}
