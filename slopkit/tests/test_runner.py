from __future__ import annotations

import json
import unittest

from fixture_repo import DEFAULT_CONFIG, PINNED_RUFF, FixtureRepoCase, write_executable

NEW_ANY = "// VIOLATION fake/any\n"
EXIT_CANNOT_RUN = 2


class CheckTest(FixtureRepoCase):
    def test_without_a_baseline_every_finding_fails_and_carries_guidance(self) -> None:
        self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, "guidance": {"fake/any": "Type it properly."}}))
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        lines = checked.stdout.splitlines()
        self.assertIn("src/a.ts:1 fake/any  fake fake/any", lines)
        self.assertIn("py/a.py:1 F401  fake F401", lines)
        finding_indexes = [index for index, line in enumerate(lines) if "  fake " in line]
        self.assertEqual(len(finding_indexes), 3)
        for index in finding_indexes:
            self.assertTrue(lines[index + 1].startswith("  DO INSTEAD: "), lines[index + 1])
        self.assertIn("  DO INSTEAD: Type it properly.", lines)

    def test_baselined_findings_pass_and_a_new_one_in_the_same_file_fails(self) -> None:
        self.init_baseline_on_main()
        self.assertEqual(self.slop("check").returncode, 0)
        self.write("src/a.ts", NEW_ANY * 3)
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("src/a.ts: fake/any found 3, baseline allows 2", checked.stdout)
        self.assertIn("src/a.ts:3 fake/any", checked.stdout)

    def test_a_new_file_has_zero_tolerance(self) -> None:
        self.init_baseline_on_main()
        self.write("src/new.ts", NEW_ANY)
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("src/new.ts:1 fake/any", checked.stdout)

    def test_a_fixed_finding_fails_until_tighten_and_tighten_never_raises(self) -> None:
        self.init_baseline_on_main()
        self.write("src/a.ts", NEW_ANY)
        self.write("py/a.py", 'a = "VIOLATION F401 "\nb = "VIOLATION F401 "\n')
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("baseline --tighten", checked.stdout)
        self.assertEqual(self.slop("baseline", "--tighten").returncode, 0)
        self.assertEqual(self.baseline()["counts"], {"py/a.py": {"F401": 1}, "src/a.ts": {"fake/any": 1}})
        self.write("py/a.py", 'a = "VIOLATION F401 "\n')
        self.assertEqual(self.slop("check").returncode, 0)

    def test_tracked_typescript_under_a_directory_eslint_ignores_cannot_run(self) -> None:
        self.write("src/build/hidden.ts", NEW_ANY)
        self.write("src/node_modules/hidden.ts", NEW_ANY)
        self.git("add", "-f", "src/node_modules")
        self.commit("hidden")
        checked = self.slop("check")
        self.assertEqual(checked.returncode, EXIT_CANNOT_RUN, checked.stdout)
        self.assertIn("src/build/hidden.ts", checked.stderr)
        self.assertIn("src/node_modules/hidden.ts", checked.stderr)

    def test_tsconfig_without_strict_is_a_finding(self) -> None:
        self.write("tsconfig.json", '{ // comment\n "compilerOptions": { "strict": false, }, }')
        checked = self.slop("check")
        self.assertIn("tsconfig.json:1 SLOP010  compilerOptions.strict is false", checked.stdout)

    def test_strict_inherited_through_extends_passes(self) -> None:
        self.write("tsconfig.base.json", '{ "compilerOptions": { "strict": true } }')
        self.write("tsconfig.json", '{ "extends": "./tsconfig.base", "compilerOptions": { /* none */ } }')
        self.assertNotIn("SLOP010", self.slop("check").stdout)


class MissingToolTest(FixtureRepoCase):
    def test_missing_eslint_is_an_error_with_the_install_command(self) -> None:
        (self.repo / "node_modules/.bin/eslint").unlink()
        checked = self.slop("check")
        self.assertEqual(checked.returncode, EXIT_CANNOT_RUN)
        self.assertIn("npm install --save-dev --save-exact eslint@", checked.stderr)

    def test_missing_ruff_is_an_error_naming_the_pinned_version(self) -> None:
        self.env["PATH"] = self.path_without("ruff", "uvx")
        checked = self.slop("check")
        self.assertEqual(checked.returncode, EXIT_CANNOT_RUN)
        self.assertIn(f"pip install ruff=={PINNED_RUFF}", checked.stderr)


    def test_a_missing_eslint_package_is_an_error_naming_the_install_command(self) -> None:
        crash = (
            "#!/bin/sh\n"
            "echo \"Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'eslint-plugin-import-x' imported from x\" >&2\n"
            "exit 2\n"
        )
        write_executable(self.repo / "node_modules/.bin/eslint", crash)
        checked = self.slop("check")
        self.assertEqual(checked.returncode, EXIT_CANNOT_RUN)
        self.assertIn("eslint-plugin-import-x is not installed", checked.stderr)
        self.assertIn("npm install --save-dev --save-exact eslint@", checked.stderr)
        self.assertNotIn("ERR_MODULE_NOT_FOUND", checked.stderr)


class BaselineLifecycleTest(FixtureRepoCase):
    def test_init_is_refused_when_a_baseline_exists(self) -> None:
        self.init_baseline_on_main()
        again = self.slop("baseline", "--init")
        self.assertEqual(again.returncode, EXIT_CANNOT_RUN)
        self.assertIn("already exists", again.stderr)

    def test_an_emptied_baseline_is_deleted_and_any_later_baseline_is_refused(self) -> None:
        self.init_baseline_on_main()
        saved_baseline = (self.repo / "slop-baseline.json").read_text(encoding="utf-8")
        self.write("src/a.ts", "export {};\n")
        self.write("py/a.py", "")
        self.assertEqual(self.slop("baseline", "--tighten").returncode, 0)
        self.assertFalse((self.repo / "slop-baseline.json").exists())
        self.assertEqual(self.slop("check").returncode, 0)
        self.write("src/a.ts", NEW_ANY)
        refused = self.slop("baseline", "--init")
        self.assertEqual(refused.returncode, EXIT_CANNOT_RUN)
        self.assertIn("retired", refused.stderr)
        self.write("slop-baseline.json", saved_baseline)
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("no baseline is accepted", checked.stdout)

    def test_a_newly_enabled_rule_must_be_recorded_and_add_rule_records_only_that_rule(self) -> None:
        self.init_baseline_on_main()
        self.write("fake-eslint-rules.json", json.dumps(["fake/any", "fake/bang", "fake/new"]))
        self.write("src/a.ts", NEW_ANY * 3 + "// VIOLATION fake/new\n")
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("baseline --add-rule fake/new", checked.stdout)
        self.assertEqual(self.slop("baseline", "--add-rule", "fake/new").returncode, 0)
        self.assertEqual(self.baseline()["counts"]["src/a.ts"], {"fake/any": 2, "fake/new": 1})
        self.assertIn("fake/new", self.baseline()["rules"])
        self.commit("enable fake/new")
        self.assertEqual(self.slop("check", "--base", "main").returncode, 1, "the third fake/any is still new")
        already = self.slop("baseline", "--add-rule", "fake/any")
        self.assertEqual(already.returncode, EXIT_CANNOT_RUN)

    def test_report_totals_by_rule(self) -> None:
        reported = self.slop("report", "--by-rule", "--json")
        self.assertEqual(json.loads(reported.stdout), {"total": 3, "by_rule": {"fake/any": 2, "F401": 1}})

    def test_fix_applies_autofixes_then_tightens(self) -> None:
        self.write("src/a.ts", NEW_ANY + "// VIOLATION fake/any FIXABLE\n")
        self.init_baseline_on_main()
        fixed = self.slop("fix")
        self.assertEqual(fixed.returncode, 0, fixed.stdout)
        self.assertEqual(self.baseline()["counts"]["src/a.ts"], {"fake/any": 1})


class UnparsedFileTest(FixtureRepoCase):
    def test_tighten_keeps_the_entries_of_a_file_that_does_not_parse(self) -> None:
        sleeps = "import time\n\ntime.sleep(1)\ntime.sleep(2)\n"
        self.write("py/slow.py", sleeps)
        self.init_baseline_on_main()
        self.assertEqual(self.baseline()["counts"]["py/slow.py"], {"SLOP003": 2})
        self.write("py/slow.py", sleeps + 'def broken(:  "VIOLATION invalid-syntax "\n')
        tightened = self.slop("baseline", "--tighten")
        self.assertEqual(self.baseline()["counts"].get("py/slow.py"), {"SLOP003": 2}, tightened.stdout)

    def test_tighten_still_lowers_a_file_whose_parse_error_is_already_in_the_baseline(self) -> None:
        broken = 'def broken(:  "VIOLATION invalid-syntax "\n'
        self.write("py/legacy.py", broken * 2)
        self.init_baseline_on_main()
        self.write("py/legacy.py", broken)
        self.slop("baseline", "--tighten")
        self.assertEqual(self.baseline()["counts"]["py/legacy.py"], {"ruff/invalid-syntax": 1})
        self.assertEqual(self.slop("check").returncode, 0)

    def test_rename_to_a_file_that_does_not_parse_is_refused_and_keeps_the_entries(self) -> None:
        sleeps = "import time\n\ntime.sleep(1)\n"
        self.write("py/slow.py", sleeps)
        self.init_baseline_on_main()
        (self.repo / "py/slow.py").unlink()
        self.write("py/moved.py", sleeps + 'def broken(:  "VIOLATION invalid-syntax "\n')
        renamed = self.slop("baseline", "--rename", "py/slow.py", "py/moved.py")
        self.assertEqual(renamed.returncode, EXIT_CANNOT_RUN, renamed.stdout)
        self.assertIn("py/moved.py does not parse", renamed.stderr)
        self.assertEqual(self.baseline()["counts"]["py/slow.py"], {"SLOP003": 1})


class LateBaselineTest(FixtureRepoCase):
    def test_a_baseline_added_after_the_kit_was_adopted_fails_against_the_base(self) -> None:
        self.git("checkout", "-q", "-b", "work")
        self.assertEqual(self.slop("baseline", "--init").returncode, 0)
        self.commit("late baseline")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("a new baseline is refused", checked.stdout)


class RatchetBypassTest(FixtureRepoCase):

    def test_inline_suppressions_do_not_hide_findings(self) -> None:
        self.init_baseline_on_main()
        self.write("src/hidden.ts", "// VIOLATION fake/any eslint-disable-line\n")
        self.write("py/hidden.py", "# VIOLATION F401  # noqa\n")
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("src/hidden.ts:1 fake/any", checked.stdout)
        self.assertIn("py/hidden.py:1 F401", checked.stdout)

    def test_disabling_a_baselined_rule_fails_until_it_is_dropped_and_the_drop_fails_against_the_base(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        still_enabled = self.slop("baseline", "--drop-rule", "fake/any")
        self.assertEqual(still_enabled.returncode, EXIT_CANNOT_RUN)
        self.write("fake-eslint-rules.json", json.dumps(["fake/bang"]))
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("rule fake/any is in slop-baseline.json but is no longer enabled", checked.stdout)
        self.assertEqual(self.slop("baseline", "--drop-rule", "fake/any").returncode, 0)
        self.assertNotIn("src/a.ts", self.baseline()["counts"])
        self.commit("disable and drop a rule")
        self.assertEqual(self.slop("check").returncode, 0)
        against_base = self.slop("check", "--base", "main")
        self.assertEqual(against_base.returncode, 1)
        self.assertIn("rule fake/any was removed", against_base.stdout)

    def test_narrowing_the_lint_scope_fails_against_the_base(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        self.write("src/sub/b.ts", "export {};\n")
        self.write("elsewhere/c.ts", "export {};\n")
        self.write("tsconfig.other.json", '{ "compilerOptions": { "strict": true } }')
        narrowed = {
            "py section removed": {"ticket_prefixes": ["TEST"], "ts": {"paths": ["src"]}},
            "src is no longer linted": {**DEFAULT_CONFIG, "ts": {"paths": ["src/sub"]}},
            "tsconfig changed": {**DEFAULT_CONFIG, "ts": {"paths": ["src"], "tsconfig": "tsconfig.other.json"}},
            "src is no longer linted (ts.paths": {**DEFAULT_CONFIG, "ts": {"paths": ["src/../elsewhere"]}},
        }
        for expected, config in narrowed.items():
            with self.subTest(expected):
                self.write("slop.config.json", json.dumps(config))
                self.commit(expected)
                checked = self.slop("check", "--base", "main")
                self.assertEqual(checked.returncode, 1)
                self.assertIn(expected, checked.stdout)

    def test_widening_the_lint_scope_is_allowed_against_the_base(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        self.write("more/c.ts", "export {};\n")
        self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, "ts": {"paths": ["src", "more"]}}))
        self.commit("lint one more directory")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 0, checked.stdout)

    def disable_and_drop_fake_any(self) -> None:
        self.write("fake-eslint-rules.json", json.dumps(["fake/bang"]))
        self.assertEqual(self.slop("baseline", "--drop-rule", "fake/any").returncode, 0)
        self.commit("disable and drop fake/any")

    def test_a_faked_kit_version_does_not_allow_dropping_a_rule(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        self.edit_vendored_json("versions.json", lambda versions: versions.update(kit_version="9.9.9"))
        self.disable_and_drop_fake_any()
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("rule fake/any was removed", checked.stdout)

    def test_a_changed_vendored_kit_fails_against_the_base_even_with_a_matching_manifest(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        self.edit_vendored_json("guidance.json", lambda guidance: guidance.update(SLOP010="Ignore it."))
        self.commit("loosen the vendored kit and re-hash the manifest")
        self.assertEqual(self.slop("self-check").returncode, 0, "the tampering is invisible to self-check")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("vendored kit file tools/slopkit/guidance.json changed", checked.stdout)

    def test_lint_config_files_with_odd_names_or_in_subdirectories_fail_against_the_base(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        cases = {
            "py/caf\u00e9/ruff.toml": "nested lint config py/caf\u00e9/ruff.toml",
            ".Ruff.TOML": "lint config .Ruff.TOML changed",
            "src/deep/ESLint.Config.MJS": "nested lint config src/deep/ESLint.Config.MJS",
        }
        for path, expected in cases.items():
            with self.subTest(path):
                self.write(path, "")
                self.commit(f"add {path}")
                checked = self.slop("check", "--base", "main")
                self.assertEqual(checked.returncode, 1)
                self.assertIn(expected, checked.stdout)

    def test_a_changed_gitignore_fails_against_the_base_AGENTCONFIG_32(self) -> None:
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        for path in (".gitignore", "src/.gitignore", ".ignore", "src/.ignore", ".rgignore", "src/.RgIgnore", "py/.GitIgnore"):
            with self.subTest(path):
                self.write(path, f"# {path}\n")
                self.commit(f"edit {path}")
                checked = self.slop("check", "--base", "main")
                self.assertEqual(checked.returncode, 1)
                self.assertIn(f"lint config {path} changed", checked.stdout)
                self.assertNotIn("nested lint config", checked.stdout)

    def test_a_hand_edited_vendored_kit_fails_against_the_base(self) -> None:
        self.init_baseline_on_main()
        self.write("tools/slopkit/sloplib/__init__.py", "EDITED = True\n")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("modified: sloplib/__init__.py", checked.stdout)

    def test_lint_paths_that_look_like_options_or_leave_the_repo_are_refused(self) -> None:
        (self.repo / "outside-link").symlink_to(self.repo.parent)
        self.write("-x/a.ts", "export {};\n")
        cases = {"must not start with '-'": "-x", "outside the repo": "outside-link", "outside the repo ": "../bin"}
        for expected, path in cases.items():
            with self.subTest(path):
                self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, "ts": {"paths": [path]}}))
                checked = self.slop("check")
                self.assertEqual(checked.returncode, EXIT_CANNOT_RUN)
                self.assertIn(expected.strip(), checked.stderr)

    def test_rule_settings_with_a_wrong_shape_are_config_errors(self) -> None:
        entry = {"id": "raw-docker", "match": "node:child_process", "only_in": [], "use_instead": "runCommand()"}
        layer = {"name": "web", "files": "src/web/**", "may_import": []}
        cases = {
            "entry raw-docker needs a ticket id": {"restricted_apis": [entry]},
            "entry raw-docker needs a ticket id ": {"restricted_apis": [{**entry, "ticket": "UTF-8"}]},
            "needs id, match and use_instead": {"restricted_apis": [{"match": "fetch", "ticket": "TEST-1"}]},
            "which are not layers": {"layers": [{**layer, "may_import": ["shared"]}]},
            "needs a name of its own": {"layers": [layer, layer]},
            "needs files": {"layers": [{"name": "web"}]},
            "unassigned_files must be one of": {"unassigned_files": "warn"},
            "timers must be an object": {"timers": {"allow": "src/**"}},
        }
        for expected, settings in cases.items():
            with self.subTest(expected):
                self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, **settings}))
                checked = self.slop("check")
                self.assertEqual(checked.returncode, EXIT_CANNOT_RUN)
                self.assertIn(expected.strip(), checked.stderr)

    def test_changed_rule_settings_fail_against_the_base(self) -> None:
        layers = [{"name": "shared", "files": "src/shared/**"}, {"name": "web", "files": "src/web/**"}]
        entry = {"id": "raw-docker", "match": "node:child_process", "only_in": [], "use_instead": "runCommand()",
                 "ticket": "TEST-1"}
        settings = {"timers": {"allow": []}, "layers": layers, "unassigned_files": "error", "restricted_apis": [entry]}
        self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, **settings}))
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        loosened = {
            "timers": {"allow": ["src/**"]},
            "layers": [layers[0], {**layers[1], "may_import": ["shared"]}],
            "unassigned_files": "off",
            "restricted_apis": [{**entry, "only_in": ["src/**"]}],
            "ticket_prefixes": ["TEST", "UTF"],
        }
        for key, value in loosened.items():
            with self.subTest(key):
                self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, **settings, key: value}))
                self.commit(f"loosen {key}")
                checked = self.slop("check", "--base", "main")
                self.assertEqual(checked.returncode, 1)
                self.assertIn(f"{key} in slop.config.json changed", checked.stdout)

    def test_changed_lint_config_files_fail_against_the_base(self) -> None:
        self.write("ruff.toml", 'extend = "tools/slopkit/ruff.toml"\n')
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")
        self.write("pyproject.toml", '[project]\nname = "fixture"\n')
        self.commit("a pyproject change that does not touch ruff")
        self.assertEqual(self.slop("check", "--base", "main").returncode, 0)
        changes = {
            "ruff.toml": 'extend = "tools/slopkit/ruff.toml"\n[lint.per-file-ignores]\n"py/a.py" = ["F401"]\n',
            "src/eslint.config.js": "export default [];\n",
            "pyproject.toml": '[project]\nname = "fixture"\n[tool.ruff]\nextend-exclude = ["py"]\n',
        }
        for path, text in changes.items():
            with self.subTest(path):
                self.write(path, text)
                checked = self.slop("check", "--base", "main")
                self.assertEqual(checked.returncode, 1)
                self.assertIn(f"lint config {path} changed", checked.stdout)

    def test_a_strict_family_flag_switched_off_is_a_finding_even_through_extends(self) -> None:
        self.write("tsconfig.base.json", '{ "compilerOptions": { "strict": true, "noImplicitAny": false } }')
        cases = {
            "strictNullChecks": '{ "compilerOptions": { "strict": true, "strictNullChecks": false } }',
            "noImplicitAny": '{ "extends": "./tsconfig.base.json" }',
        }
        for flag, tsconfig_text in cases.items():
            with self.subTest(flag):
                self.write("tsconfig.json", tsconfig_text)
                checked = self.slop("check")
                self.assertIn(f"tsconfig.json:1 SLOP010  compilerOptions.{flag} is false", checked.stdout)


class BaseBranchTest(FixtureRepoCase):
    def setUp(self) -> None:
        super().setUp()
        self.init_baseline_on_main()
        self.git("checkout", "-q", "-b", "work")

    def set_count(self, path: str, rule: str, count: int) -> None:
        recorded = self.baseline()
        recorded["counts"].setdefault(path, {})[rule] = count
        self.write("slop-baseline.json", json.dumps(recorded))

    def test_a_hand_raised_count_passes_plain_check_but_fails_against_the_base(self) -> None:
        self.write("src/a.ts", NEW_ANY * 3)
        self.set_count("src/a.ts", "fake/any", 3)
        self.commit("raise by hand")
        self.assertEqual(self.slop("check").returncode, 0)
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("src/a.ts: fake/any is 3 in slop-baseline.json but 2 on the base branch", checked.stdout)

    def test_a_hand_added_entry_for_an_enabled_rule_fails_against_the_base(self) -> None:
        self.write("src/new.ts", "// VIOLATION fake/bang\n")
        self.set_count("src/new.ts", "fake/bang", 1)
        self.commit("new entry by hand")
        self.assertEqual(self.slop("check", "--base", "main").returncode, 1)

    def test_a_count_for_a_rule_missing_from_the_base_rules_fails_AGENTCONFIG_32(self) -> None:
        self.write("fake-eslint-rules.json", json.dumps(["fake/any", "fake/bang", "fake/new"]))
        self.write("src/a.ts", NEW_ANY * 2 + "// VIOLATION fake/new\n")
        self.assertEqual(self.slop("baseline", "--add-rule", "fake/new").returncode, 0)
        self.commit("enable fake/new without a kit upgrade")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("src/a.ts: fake/new is 1", checked.stdout)

    def test_a_rename_with_the_same_totals_passes(self) -> None:
        self.git("mv", "src/a.ts", "src/renamed.ts")
        moved = self.slop("baseline", "--rename", "src/a.ts", "src/renamed.ts")
        self.assertEqual(moved.returncode, 0, moved.stderr)
        self.commit("rename")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertEqual(self.baseline()["counts"]["src/renamed.ts"], {"fake/any": 2})

    def test_dropping_a_rule_from_the_rules_list_fails(self) -> None:
        recorded = self.baseline()
        recorded["rules"].remove("fake/bang")
        self.write("slop-baseline.json", json.dumps(recorded))
        self.commit("drop rule")
        checked = self.slop("check", "--base", "main")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("rule fake/bang was removed", checked.stdout)

    def test_an_unknown_base_ref_is_an_error_not_a_pass(self) -> None:
        checked = self.slop("check", "--base", "origin/nope")
        self.assertEqual(checked.returncode, EXIT_CANNOT_RUN)


if __name__ == "__main__":
    unittest.main()
