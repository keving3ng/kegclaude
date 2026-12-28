import { noComment } from "../../eslint/rules/no-comment.js";

import { ruleTester } from "./rule-tester.mjs";

const banned = { messageId: "noComment" };

ruleTester.run("no-comment", noComment, {
  valid: [
    "const url = 'http://example.com';",
    "#!/usr/bin/env node\nconst one = 1;",
    '/// <reference types="node" />\nconst one = 1;',
  ],
  invalid: [
    { code: "// why this is fine\nconst one = 1;", errors: [banned] },
    { code: "const one = 1; // trailing", errors: [banned] },
    { code: "/** Documented. */\nfunction one() {}", errors: [banned] },
  ],
});
