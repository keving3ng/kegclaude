import path from "node:path";

import { double } from "@lib/math";

import { GREETING } from "./local";

const SECONDS_PER_MINUTE = 60;

export interface Greeting {
  text: string;
  seconds: number;
}

export function buildGreeting(fileName: string, minutes: number): Greeting {
  if (minutes < 0) {
    throw new Error(`minutes must not be negative, got ${String(minutes)}`);
  }
  const label = path.basename(fileName, process.env.GREETING_SUFFIX);
  return { text: `${GREETING} ${label}`, seconds: double(minutes) * SECONDS_PER_MINUTE };
}
