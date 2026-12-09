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
const DECLARED_GLOBALS = { globals: { process: "readonly" } };
const invalidEntry = (id) => [{ messageId: "invalidEntry", data: { id } }];

ruleTester.run("keg/restricted-api", restrictedApi, {
  valid: [
    { code: 'import { execFile } from "node:child_process";', filename: inRepo("src/proc/run.ts"), settings },
    { code: "export const port = process.env.PORT;", filename: inRepo("src/config.ts"), settings },
    { code: 'import fs from "node:fs"; process.exit(1);', filename: web, settings },
    { code: "function read(process) { return process.env; }", filename: web, settings },
    { code: "const env = settings.process.env;", filename: web, settings },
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
