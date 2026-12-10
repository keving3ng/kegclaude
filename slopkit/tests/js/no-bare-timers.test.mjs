import { noBareTimers } from "../../eslint/rules/no-bare-timers.js";
import { inRepo, ruleTester } from "./rule-tester.mjs";

const USE_INSTEAD = "retry.withBackoff() in src/scheduler";
const bare = (name) => ({ messageId: "bareTimer", data: { name, useInstead: USE_INSTEAD } });
const outside = inRepo("src/web/page.ts");

ruleTester.run("keg/no-bare-timers", noBareTimers, {
  valid: [
    { code: "setTimeout(run, 100);", filename: inRepo("src/scheduler/retry.ts") },
    { code: 'import { setTimeout } from "node:timers/promises";', filename: inRepo("src/scheduler/deep/wait.ts") },
    { code: "await ready;", filename: outside },
    { code: "function later(setTimeout) { setTimeout(); }", filename: outside },
    { code: "var setTimeout = fakeTimer; setTimeout(run);", filename: outside, languageOptions: { sourceType: "script" } },
    { code: "const waiter = { waitFor: 1 }; waiter.waitFor;", filename: outside },
  ],
  invalid: [
    { code: "setTimeout(run, 100);", filename: outside, errors: [bare("setTimeout")] },
    { code: "setInterval(run, 100);", filename: outside, errors: [bare("setInterval")] },
    { code: "setTimeout(run, 100);", filename: outside, languageOptions: { globals: { setTimeout: "readonly" } }, errors: [bare("setTimeout")] },
    { code: "var later = setTimeout;", filename: outside, languageOptions: { sourceType: "script" }, errors: [bare("setTimeout")] },
    { code: "setImmediate(run);", filename: outside, errors: [bare("setImmediate")] },
    { code: "const wait = setTimeout;", filename: outside, errors: [bare("setTimeout")] },
    { code: "globalThis.setTimeout(run, 100);", filename: outside, errors: [bare("setTimeout")] },
    { code: 'import { setTimeout as pause } from "timers/promises";', filename: outside, errors: [bare("timers/promises")] },
    { code: 'const timers = require("node:timers");', filename: outside, errors: [bare("node:timers")] },
    { code: 'const timers = await import("node:timers/promises");', filename: outside, errors: [bare("node:timers/promises")] },
    { code: "await sleep(100);", filename: outside, errors: [bare("sleep()")] },
    { code: "await helpers.delay(100);", filename: outside, errors: [bare("delay()")] },
    { code: "await page.wait(100);", filename: outside, errors: [bare("wait()")] },
    { code: "setTimeout(run, 100);", filename: inRepo("src/scheduler.ts"), errors: [bare("setTimeout")] },
  ],
});
