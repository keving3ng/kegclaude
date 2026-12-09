import { fromA } from "./cycle-a";

export const fromB = "b";
export const useA = fromA;
