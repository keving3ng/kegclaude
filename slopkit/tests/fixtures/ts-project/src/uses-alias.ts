import { double } from "@lib/math";

export function triple(value: number): number {
  return double(value) + value;
}
