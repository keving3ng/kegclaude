// Reads the repo-owned slop.config.json, the same file slop.py reads.

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

const CONFIG_NAME = "slop.config.json";
const DEFAULT_TS_PATHS = ["src"];
const DEFAULT_TSCONFIG = "tsconfig.json";

function readRawConfig(root) {
  const configPath = path.join(root, CONFIG_NAME);
  if (!existsSync(configPath)) {
    throw new Error(`${configPath} not found. kegConfig({ root }) needs the repo root that holds ${CONFIG_NAME}.`);
  }
  return JSON.parse(readFileSync(configPath, "utf8"));
}

export function readRepoConfig(root) {
  const raw = readRawConfig(root);
  const typescript = raw.ts ?? {};
  return {
    root,
    tsPaths: typescript.paths ?? DEFAULT_TS_PATHS,
    tsconfig: path.join(root, typescript.tsconfig ?? DEFAULT_TSCONFIG),
    react: typescript.react === true,
    ticketPrefixes: raw.ticket_prefixes ?? [],
    timers: raw.timers ?? { allow: [] },
    layers: raw.layers ?? [],
    unassignedFiles: raw.unassigned_files ?? "off",
    restrictedApis: raw.restricted_apis ?? [],
  };
}
