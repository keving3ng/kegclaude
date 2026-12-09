import { double } from "../lib/math";

export function quadruple(value: number): number {
  return double(double(value));
}
