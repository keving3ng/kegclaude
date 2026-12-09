import { preferPathAlias } from "../../eslint/rules/prefer-path-alias.js";
import { withSettings } from "./boundary-settings.mjs";
import { inRepo, ruleTester } from "./rule-tester.mjs";

const settings = withSettings({});
const web = inRepo("src/web/pages/home.ts");
const useAlias = (alias) => [{ messageId: "useAlias", data: { alias } }];

ruleTester.run("keg/prefer-path-alias", preferPathAlias, {
  valid: [
    { code: 'import { Kind } from "@shared/types";', filename: web, settings },
    { code: 'import React from "react";', filename: web, settings },
    { code: 'import { build } from "./build";', filename: inRepo("scripts/release.ts"), settings },
    { code: 'import { nav } from "./nav";', filename: web, settings: withSettings({ aliases: [] }) },
  ],
  invalid: [
    {
      code: 'import { Kind } from "../../shared/types";',
      output: 'import { Kind } from "@shared/types";',
      filename: web,
      settings,
      errors: useAlias("@shared/types"),
    },
    {
      code: "import { readConfig } from '../../shared/config';",
      output: "import { readConfig } from '@config';",
      filename: web,
      settings,
      errors: useAlias("@config"),
    },
    {
      code: 'import { nav } from "./nav";',
      output: 'import { nav } from "@/web/pages/nav";',
      filename: web,
      settings,
      errors: useAlias("@/web/pages/nav"),
    },
    {
      code: 'export { Kind } from "../../shared/types.js";',
      output: 'export { Kind } from "@shared/types.js";',
      filename: web,
      settings,
      errors: useAlias("@shared/types.js"),
    },
    {
      code: 'const types = await import("../../shared/types");',
      output: 'const types = await import("@shared/types");',
      filename: web,
      settings,
      errors: useAlias("@shared/types"),
    },
  ],
});
