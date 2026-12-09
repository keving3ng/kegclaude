import { noRepeatedString } from "../../eslint/rules/no-repeated-string.js";
import { ruleTester } from "./rule-tester.mjs";

const repeated = (text, count) => ({ messageId: "repeated", data: { text: JSON.stringify(text), count: String(count) } });

ruleTester.run("keg/no-repeated-string", noRepeatedString, {
  valid: [
    'const first = "pending"; const second = "pending";',
    'import a from "pkg"; import b from "pkg"; export * from "pkg"; export { c } from "pkg";',
    'type State = "pending"; type Other = "pending" | "done"; let state: "pending";',
    'const first = { "content-type": 1 }; const second = { "content-type": 2 }; const third = { "content-type": 3 };',
    'const separators = ["/", "/", "/", "", "", ""];',
    'const PENDING = "pending"; use(PENDING, PENDING, PENDING);',
  ],
  invalid: [
    { code: 'use("pending", "pending", "pending");', errors: [repeated("pending", 3)] },
    { code: 'if (a === "ok" || b === "ok" || c === "ok" || d === "ok") { run(); }', errors: [repeated("ok", 4)] },
    { code: 'use("one", "one", "one", "two", "two", "two");', errors: [repeated("one", 3), repeated("two", 3)] },
  ],
});
