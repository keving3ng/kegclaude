import { noInlineSuppression } from "../../eslint/rules/no-inline-suppression.js";
import { ruleTester } from "./rule-tester.mjs";

// A bare "eslint-disable" switches every rule off inside RuleTester, this one included. kegConfig sets
// noInlineConfig so that cannot happen in a repo; tests/fixtures/ts-project/src/violations/inline-suppression.ts
// covers the bare forms through the real config.

const banned = (kind) => ({ messageId: "noSuppression", data: { kind } });

ruleTester.run("keg/no-inline-suppression", noInlineSuppression, {
  valid: [
    "// eslint is configured in eslint.config.js",
    "// the global registry is created at startup",
    "/** @param value the eslint-disable text is not at the start */",
  ],
  invalid: [
    { code: "/* eslint-disable no-bitwise */", errors: [banned("eslint-disable")] },
    { code: "/* eslint-enable no-bitwise */", errors: [banned("eslint-enable")] },
    { code: "const mask = 1; // eslint-disable-line no-bitwise", errors: [banned("eslint-disable-line")] },
    { code: "// eslint-disable-next-line no-bitwise\nconst mask = 1;", errors: [banned("eslint-disable-next-line")] },
    {
      code: "// eslint-disable-next-line no-bitwise -- flag mask needs it (BULLPEN-12)\nconst mask = 1;",
      errors: [banned("eslint-disable-next-line")],
    },
    { code: '/* eslint no-bitwise: "off" */', errors: [banned("/* eslint */")] },
    { code: "/* global process */", errors: [banned("/* global */")] },
    { code: "/* globals process, window */", errors: [banned("/* globals */")] },
    { code: "/* exported helper */", errors: [banned("/* exported */")] },
  ],
});
