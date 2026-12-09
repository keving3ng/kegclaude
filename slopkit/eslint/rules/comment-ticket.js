// SLOP001 keg/comment-ticket: a comment that admits a shortcut must carry a ticket id.

import { kegSettings } from "./keg-settings.js";

// Upper-case tags count anywhere. In lower case "todo" and "hack" are ordinary words ("the todo list"),
// so they only count when written as a tag: "todo:" or "todo(".
const UPPER_CASE_TAG = /\b(TODO|HACK|XXX)\b/;
const LOWER_CASE_TAG = /\b(todo|hack|xxx)(?=\s*[:(])/i;
const PHRASE = /\b(fixme|for now|temporary|temporarily|workaround|stopgap|quick fix)\b/i;
const MARKERS = [UPPER_CASE_TAG, LOWER_CASE_TAG, PHRASE];

function findMarker(text) {
  for (const pattern of MARKERS) {
    const match = pattern.exec(text);
    if (match !== null) {
      return match[0];
    }
  }
  return null;
}
const NEVER_MATCHES = /(?!)/;
const REGEXP_SPECIAL = /[.*+?^${}()|[\]\\]/g;

function escapeForRegExp(text) {
  return text.replace(REGEXP_SPECIAL, "\\$&");
}

function ticketPattern(prefixes) {
  if (prefixes.length === 0) {
    return NEVER_MATCHES;
  }
  return new RegExp(`\\b(${prefixes.map(escapeForRegExp).join("|")})-\\d+\\b`);
}

export const commentTicket = {
  meta: {
    type: "problem",
    docs: { description: "Comments that admit a shortcut need a ticket id" },
    schema: [],
    messages: {
      needsTicket:
        'This comment says "{{marker}}" without a ticket id. Fix it now, or file a ticket and put its id here ({{example}}). Do not explain a shortcut in a comment.',
    },
  },
  create(context) {
    const { ticketPrefixes } = kegSettings(context);
    const ticket = ticketPattern(ticketPrefixes);
    const example = `${ticketPrefixes[0] ?? "PREFIX"}-123`;
    return {
      Program() {
        for (const comment of context.sourceCode.getAllComments()) {
          const marker = findMarker(comment.value);
          if (marker !== null && !ticket.test(comment.value)) {
            context.report({ loc: comment.loc, messageId: "needsTicket", data: { marker, example } });
          }
        }
      },
    };
  },
};
