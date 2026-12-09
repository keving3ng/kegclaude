// SLOP001 keg/comment-ticket: a comment that admits a shortcut must carry a ticket id.

import { kegSettings } from "./keg-settings.js";
import { hasTicket } from "./ticket.js";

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
    const example = `${ticketPrefixes[0] ?? "PREFIX"}-123`;
    return {
      Program() {
        for (const comment of context.sourceCode.getAllComments()) {
          const marker = findMarker(comment.value);
          if (marker !== null && !hasTicket(comment.value, ticketPrefixes)) {
            context.report({ loc: comment.loc, messageId: "needsTicket", data: { marker, example } });
          }
        }
      },
    };
  },
};
