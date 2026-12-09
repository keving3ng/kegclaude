// The `keg` ESLint plugin: the kit's own rules.

import { commentTicket } from "./comment-ticket.js";
import { noBareTimers } from "./no-bare-timers.js";
import { noInlineSuppression } from "./no-inline-suppression.js";
import { noRepeatedString } from "./no-repeated-string.js";
import { noSwallowedCatch } from "./no-swallowed-catch.js";

export const kegPlugin = {
  meta: { name: "keg" },
  rules: {
    "comment-ticket": commentTicket,
    "no-bare-timers": noBareTimers,
    "no-inline-suppression": noInlineSuppression,
    "no-repeated-string": noRepeatedString,
    "no-swallowed-catch": noSwallowedCatch,
  },
};
