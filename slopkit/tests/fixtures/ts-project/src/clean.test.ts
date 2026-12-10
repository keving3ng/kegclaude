import { double } from "@lib/math";

export function expectDoubles(): boolean {
  return double(21) === 42;
}
