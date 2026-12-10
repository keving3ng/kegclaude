import { execFileSync } from "node:child_process";

export function runCommand(command: string): string {
  return execFileSync(command, { encoding: "utf8" });
}
