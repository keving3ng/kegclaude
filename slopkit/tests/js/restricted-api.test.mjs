import { restrictedApi } from "../../eslint/rules/restricted-api.js";
import { withSettings } from "./boundary-settings.mjs";
import { inRepo, ruleTester } from "./rule-tester.mjs";

const settings = withSettings({});
const web = inRepo("src/web/pages/home.ts");
const docker = {
  messageId: "restricted",
  data: { match: "node:child_process", onlyIn: "src/proc/**", useInstead: "runCommand() in src/proc/run.ts", ticket: "BULLPEN-123" },
};
const env = {
  messageId: "restricted",
  data: { match: "process.env", onlyIn: "src/config.ts", useInstead: "readConfig() in src/config.ts", ticket: "BULLPEN-124" },
};
const entry = (overrides) => ({ id: "raw-fetch", match: "fetch", only_in: [], use_instead: "get() in src/client.ts", ticket: "BULLPEN-9", ...overrides });
const dynamic = (how) => ({ messageId: "dynamicLoad", data: { how } });
const DOCKER_ENTRY = { id: "raw-docker", match: "node:child_process", only_in: ["src/proc/**"], use_instead: "runCommand()", ticket: "BULLPEN-123" };
const DECLARED_GLOBALS = { globals: { process: "readonly" } };
const invalidEntry = (id) => [{ messageId: "invalidEntry", data: { id } }];

ruleTester.run("keg/restricted-api", restrictedApi, {
  valid: [
    { code: 'import { execFile } from "node:child_process";', filename: inRepo("src/proc/run.ts"), settings },
    { code: "export const port = process.env.PORT;", filename: inRepo("src/config.ts"), settings },
    { code: 'import fs from "node:fs"; process.exit(1);', filename: web, settings },
    { code: "function read(process) { return process.env; }", filename: web, settings },
    { code: "const env = settings.process.env;", filename: web, settings },
    { code: "const { argv, exitCode } = process;", filename: web, settings },
    { code: 'if (typeof process !== "undefined") { run(); }', filename: web, settings },
    { code: 'const argv = process["argv"]; globalThis.process.exit(1); const title = globalThis.document.title;', filename: web, settings },
    { code: "const loaded = require(name); const other = await import(name);", filename: inRepo("src/proc/run.ts"), settings: withSettings({ restrictedApis: [DOCKER_ENTRY] }) },
    { code: 'import { createRequire } from "node:module";', filename: web, settings: withSettings({ restrictedApis: [] }) },
  ],
  invalid: [
    { code: 'import { execFile } from "node:child_process";', filename: web, settings, errors: [docker] },
    { code: 'import { execFile } from "child_process";', filename: web, settings, errors: [docker] },
    { code: 'const { execFile } = require("node:child_process");', filename: web, settings, errors: [docker] },
    { code: 'const childProcess = await import("node:child_process");', filename: web, settings, errors: [docker] },
    { code: 'export { execFile } from "node:child_process";', filename: web, settings, errors: [docker] },
    { code: "const port = process.env.PORT;", filename: web, settings, errors: [env] },
    { code: 'const port = process["env"].PORT;', filename: web, settings, errors: [env] },
    { code: "const { PORT } = globalThis.process.env;", filename: web, settings, errors: [env] },
    { code: "const port = process.env.PORT;", filename: inRepo("src/config.test.ts"), settings, errors: [env] },
    { code: "const port = process.env.PORT;", filename: web, settings, languageOptions: DECLARED_GLOBALS, errors: [env] },
    { code: "const { env } = process;", filename: web, settings, errors: [env] },
    { code: "const { env: settingsFromEnv } = process;", filename: web, settings, errors: [env] },
    { code: "const { argv, ...rest } = process;", filename: web, settings, errors: [env] },
    { code: "const { [name]: value } = process;", filename: web, settings, errors: [env] },
    { code: "const runtime = process; runtime.env.PORT;", filename: web, settings, errors: [env] },
    { code: "let runtime; runtime = process;", filename: web, settings, errors: [env] },
    { code: "read(process);", filename: web, settings, errors: [env] },
    { code: "const value = process[name];", filename: web, settings, errors: [env] },
    { code: "const { process: runtime } = globalThis;", filename: web, settings, errors: [env] },
    { code: "const everything = globalThis; everything.process.env;", filename: web, settings, errors: [env] },
    { code: "const { PORT } = (0, process).env;", filename: web, settings, errors: [env] },
    { code: "const loaded = require(name);", filename: web, settings, errors: [dynamic("require()")] },
    { code: "const loaded = require(`node:child_process`);", filename: web, settings, errors: [dynamic("require()")] },
    { code: "const load = require; load(name);", filename: web, settings, errors: [dynamic("require")] },
    { code: 'const loaded = require.call(null, "node:child_process");', filename: web, settings, errors: [dynamic("require")] },
    { code: 'const loaded = module.require("node:child_process");', filename: web, settings, errors: [dynamic("module.require")] },
    { code: "const loaded = await import(name);", filename: web, settings, errors: [dynamic("import()")] },
    { code: 'const loaded = await import("node:" + "child_process");', filename: web, settings, errors: [dynamic("import()")] },
    { code: 'import { createRequire } from "node:module";', filename: web, settings, errors: [dynamic("node:module")] },
    { code: 'import { createRequire } from "module";', filename: web, settings, errors: [dynamic("module")] },
    { code: 'const { createRequire } = require("node:module");', filename: web, settings, errors: [dynamic("node:module")] },
    {
      code: 'const page = await fetch("/"); const other = window.fetch("/");',
      filename: web,
      settings: withSettings({ restrictedApis: [entry({})] }),
      errors: [{ messageId: "restricted" }, { messageId: "restricted" }],
    },
    { code: "export {};", filename: web, settings: withSettings({ restrictedApis: [entry({ ticket: undefined })] }), errors: invalidEntry("raw-fetch") },
    { code: "export {};", filename: web, settings: withSettings({ restrictedApis: [entry({ ticket: "UTF-8" })] }), errors: invalidEntry("raw-fetch") },
    { code: "export {};", filename: web, settings: withSettings({ restrictedApis: [entry({ ticket: "OTHER-5" })] }), errors: invalidEntry("raw-fetch") },
    { code: "export {};", filename: web, settings: withSettings({ restrictedApis: [entry({ use_instead: "" })] }), errors: invalidEntry("raw-fetch") },
    { code: "export {};", filename: web, settings: withSettings({ restrictedApis: [{ match: "fetch" }] }), errors: invalidEntry("(no id)") },
  ],
});
