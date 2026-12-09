import { importBoundary } from "../../eslint/rules/import-boundary.js";
import { withSettings } from "./boundary-settings.mjs";
import { inRepo, ruleTester } from "./rule-tester.mjs";

const settings = withSettings({});
const web = inRepo("src/web/pages/home.ts");
const WEB_MAY_IMPORT = "shared (src/shared/**), http (src/http/**, src/client.ts)";
const denied = (from, target, allowed) => ({ messageId: "denied", data: { from, target, allowed } });

ruleTester.run("keg/import-boundary", importBoundary, {
  valid: [
    { code: 'import { nav } from "./nav";', filename: web, settings },
    { code: 'import { Kind } from "../../shared/types";', filename: web, settings },
    { code: 'import { Kind } from "@shared/types";', filename: web, settings },
    { code: 'import { get } from "@/client";', filename: web, settings },
    { code: 'import React from "react"; import fs from "node:fs";', filename: web, settings },
    { code: 'import { helper } from "../../webhooks/a";', filename: web, settings },
    { code: 'import { queue } from "./coordinator/queue";', filename: inRepo("src/main.ts"), settings },
    { code: 'import { queue } from "../coordinator/queue";', filename: inRepo("src/webhooks/a.ts"), settings: withSettings({ unassignedFiles: "off" }) },
    { code: 'import { queue } from "../../coordinator/queue";', filename: web, settings: withSettings({ layers: [] }) },
  ],
  invalid: [
    { code: 'import { queue } from "../../coordinator/queue";', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'import { queue } from "@/coordinator/queue";', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'import type { Queue } from "@/coordinator/queue";', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'export { queue } from "../../coordinator/queue.js";', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'export * from "../../coordinator";', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'const queue = await import("../../coordinator/queue");', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'const queue = require("../../coordinator/queue");', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'import queue = require("../../coordinator/queue");', filename: web, settings, errors: [denied("web", "coordinator", WEB_MAY_IMPORT)] },
    { code: 'import { home } from "../web/pages/home";', filename: inRepo("src/shared/types.ts"), settings, errors: [denied("shared", "web", "no other layer")] },
    { code: "export const helper = 1;", filename: inRepo("src/webhooks/a.ts"), settings, errors: [{ messageId: "unassigned" }] },
  ],
});
