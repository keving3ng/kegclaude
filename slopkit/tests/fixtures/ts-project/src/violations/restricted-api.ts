import { execFileSync } from "node:child_process";

export function listFiles(): string {
  return execFileSync("ls", { encoding: "utf8" });
}
