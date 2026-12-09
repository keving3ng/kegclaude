import { commentTicket } from "../../eslint/rules/comment-ticket.js";
import { ruleTester } from "./rule-tester.mjs";

const needsTicket = (marker) => ({ messageId: "needsTicket", data: { marker, example: "BULLPEN-123" } });

ruleTester.run("keg/comment-ticket", commentTicket, {
  valid: [
    "// Parses the header and returns the byte length.",
    "// TODO(BULLPEN-12): remove once the migration has run",
    "/* workaround for the proxy reset, tracked in BENCH-7 */",
    "// Encodes as UTF-8.",
    "// The todo list page renders here.",
    "// Prune scratch files and temporary outputs.",
    "// temporary flag",
  ],
  invalid: [
    { code: "// TODO: handle UTF-8 input", errors: [needsTicket("TODO")] },
    { code: "// fixme later", errors: [needsTicket("fixme")] },
    { code: "/* HACK around SHA-256 */", errors: [needsTicket("HACK")] },
    { code: "// XXX", errors: [needsTicket("XXX")] },
    { code: "// todo: tidy this", errors: [needsTicket("todo")] },
    { code: "// hack(me): skip the cache", errors: [needsTicket("hack")] },
    { code: "// good enough for now", errors: [needsTicket("for now")] },
    { code: "// temporarily off", errors: [needsTicket("temporarily")] },
    { code: "// workaround", errors: [needsTicket("workaround")] },
    { code: "// stopgap until the API lands", errors: [needsTicket("stopgap")] },
    { code: "// quick fix", errors: [needsTicket("quick fix")] },
    { code: "// TODO OTHER-5 is not one of this repo's prefixes", errors: [needsTicket("TODO")] },
    {
      code: "// TODO: no prefixes configured, PROJ-1 cannot count",
      settings: { keg: { ticketPrefixes: [] } },
      errors: [{ messageId: "needsTicket", data: { marker: "TODO", example: "PREFIX-123" } }],
    },
  ],
});
