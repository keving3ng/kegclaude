// SLOP005 keg/restricted-api: a module or global listed in restricted_apis may only be used under its only_in paths.

import { isAllowedHere, moduleMatches } from "./boundaries.js";
import { globalReferences } from "./global-references.js";
import { importSourceVisitors } from "./import-sources.js";
import { fileInRepo, kegSettings } from "./keg-settings.js";
import { hasTicket } from "./ticket.js";

const GLOBAL_OBJECTS = new Set(["globalThis", "window", "global", "self"]);
const FIRST_LINE = { line: 1, column: 0 };
const REQUIRED_TEXT_FIELDS = ["id", "match", "use_instead"];

function isValidEntry(entry, ticketPrefixes) {
  const hasText = REQUIRED_TEXT_FIELDS.every((field) => typeof entry[field] === "string" && entry[field] !== "");
  return hasText && hasTicket(entry.ticket, ticketPrefixes);
}

function propertyName(member) {
  if (!member.computed && member.property.type === "Identifier") {
    return member.property.name;
  }
  return member.property.type === "Literal" ? member.property.value : null;
}

// Follows `a.b.c` upwards from the node for `a`. Returns the node for the whole chain, or null if it differs.
function memberChain(start, names) {
  let node = start;
  for (const name of names) {
    const { parent } = node;
    if (parent.type !== "MemberExpression" || parent.object !== node || propertyName(parent) !== name) {
      return null;
    }
    node = parent;
  }
  return node;
}

// `fetch` and `globalThis.fetch` are the same global.
function globalUse(identifier, names) {
  if (identifier.name === names[0]) {
    return memberChain(identifier, names.slice(1));
  }
  return GLOBAL_OBJECTS.has(identifier.name) ? memberChain(identifier, names) : null;
}

function globalVisitors(context, entries, report) {
  return {
    "Program:exit"(node) {
      for (const identifier of globalReferences(context.sourceCode, node)) {
        for (const entry of entries) {
          const used = globalUse(identifier, entry.match.split("."));
          if (used !== null) {
            report(used, entry);
          }
        }
      }
    },
  };
}

function mergeVisitors(first, second) {
  return { ...first, ...second };
}

export const restrictedApi = {
  meta: {
    type: "problem",
    docs: { description: "APIs listed in restricted_apis are only allowed under their only_in paths" },
    schema: [],
    messages: {
      restricted:
        "{{match}} is only allowed in {{onlyIn}}. Use {{useInstead}} instead. ({{ticket}})",
      invalidEntry:
        'restricted_apis entry "{{id}}" in slop.config.json needs id, match, use_instead and a ticket id with one of this repo\'s ticket_prefixes. Add the id of the Check ticket that asked for the restriction as "ticket".',
    },
  },
  create(context) {
    const { restrictedApis, ticketPrefixes } = kegSettings(context);
    const invalid = restrictedApis.filter((entry) => !isValidEntry(entry, ticketPrefixes));
    if (invalid.length > 0) {
      const reportInvalid = (entry) => {
        context.report({ loc: FIRST_LINE, messageId: "invalidEntry", data: { id: String(entry.id ?? "(no id)") } });
      };
      return { Program: () => invalid.forEach(reportInvalid) };
    }
    const file = fileInRepo(context);
    const entries = restrictedApis.filter((entry) => !isAllowedHere(entry, file));
    const report = (node, entry) => {
      const onlyIn = (entry.only_in ?? []).join(", ") || "no file";
      const data = { match: entry.match, onlyIn, useInstead: entry.use_instead, ticket: entry.ticket };
      context.report({ node, messageId: "restricted", data });
    };
    const importVisitors = importSourceVisitors((source) => {
      entries.filter((entry) => moduleMatches(entry.match, source.value)).forEach((entry) => report(source, entry));
    });
    return mergeVisitors(importVisitors, globalVisitors(context, entries, report));
  },
};
