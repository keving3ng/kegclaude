from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "bash_guard.py"
SPEC = importlib.util.spec_from_file_location("bash_guard", HOOK)
guard = importlib.util.module_from_spec(SPEC)
sys.modules["bash_guard"] = guard
SPEC.loader.exec_module(guard)

CWD = "/Users/kevingeng/code/kegclaude"

CASES = [
    ("rg -n 'git branch -d' docs/", None),
    ("rg 'rm -rf|git push --force|drop table|reset --hard|git clean -f' README.md", None),
    ("git commit -m 'guard: deny git push --force and rm -rf'", None),
    ("cat <<'EOF' > notes.md\ngit reset --hard\nEOF", None),
    ("git commit -m \"$(cat <<'EOF'\nAllow git branch -d; deny git branch -D and git push --force\nEOF\n)\"", None),
    ("git branch -d feature-x", None),
    ("git branch --delete feature-x", None),
    ("git -C ../other branch -d done", None),
    ("git worktree remove ../kegclaude--AGENTCONFIG-12", None),
    ("git push origin feature-x", None),
    ("git push --force-with-lease origin feature-x", None),
    ("git push --force-with-lease origin HEAD:feature-x", None),
    ("git reset --soft HEAD~1", None),
    ("git clean -n", None),
    ("git stash list", None),
    ("git stash push -u -m AGENTCONFIG-12-wip", None),
    ("git stash apply 3f2c1ab", None),
    ("git checkout -b feature-x", None),
    ("git checkout -- src/app.py", None),
    ("git restore --staged .", None),
    ("git restore src/app.py", None),
    ("rm -rf /tmp/build-42", None),
    ("rm -r build", None),
    ("sqlite3 app.db 'select count(*) from users'", None),
    ("rm -rf node_modules", "rm -rf"),
    ("rm -rf /", "rm -rf"),
    ("rm -fr ~/code", "rm -rf"),
    ("rm -r -f src", "rm -rf"),
    ("sudo rm -rf /var/lib/app", "rm -rf"),
    ("rm -rf /tmp", "rm -rf"),
    ("rm -rf /tmp/../etc", "rm -rf"),
    ("rm -rf \"$HOME/x\"", "rm -rf"),
    ("find . -name '*.pyc' | xargs rm -rf", "rm -rf"),
    ("find src -type d -exec rm -rf {} +", "rm -rf"),
    ("echo $(rm -rf src)", "rm -rf"),
    ("bash -c 'cd /srv && rm -rf data'", "rm -rf"),
    ("ssh jonas 'rm -rf /srv/app'", "rm -rf"),
    ("git push --force origin main", "push --force"),
    ("git push -f", "push --force"),
    ("git push origin feature-x --force", "push --force"),
    ("git push origin +main", "push --force"),
    ("git push --force-with-lease", "push --force-with-lease"),
    ("git push --force-with-lease origin main", "push --force-with-lease"),
    ("git push --force-with-lease origin HEAD", "push --force-with-lease"),
    ("git reset --hard", "reset --hard"),
    ("git reset --hard origin/main", "reset --hard"),
    ("cd repo && git reset --hard HEAD~3", "reset --hard"),
    ("git clean -f", "clean -f"),
    ("git clean -fdx", "clean -f"),
    ("git branch -D feature-x", "git branch -D"),
    ("git branch -d -f feature-x", "git branch -D"),
    ("git branch --delete --force feature-x", "git branch -D"),
    ("git stash", "git stash"),
    ("git stash -u", "git stash"),
    ("git stash pop", "git stash pop"),
    ("git stash drop", "git stash drop"),
    ("git stash clear", "git stash drop"),
    ("git checkout -- .", "discard whole tree"),
    ("git checkout .", "discard whole tree"),
    ("git checkout HEAD -- .", "discard whole tree"),
    ("git restore .", "discard whole tree"),
    ("git restore --staged --worktree :/", "discard whole tree"),
    ("git worktree remove --force ../old", "worktree remove --force"),
    ("psql -c 'DROP TABLE users'", "drop table"),
    ("sqlite3 app.db 'drop table users;'", "drop table"),
    ("echo 'DROP TABLE users;' | psql app", "drop table"),
    ("docker exec db psql -U app -c 'drop table users'", "drop table"),
    ("psql app <<'SQL'\nDROP TABLE users;\nSQL", "drop table"),
    ("echo 'unterminated rm -rf x", "unparsed"),
    ("git push origin --delete feature-x", None),
    ("git push -d origin feature/main-menu", None),
    ("git push origin :feature-x", None),
    ("git push origin :refs/heads/claude/maintenance", None),
    ("git push origin main", None),
    ("git push origin HEAD:main", None),
    ("git update-ref -d refs/heads/feature-x", None),
    ("git update-ref -d refs/remotes/origin/main", None),
    ("git checkout main", None),
    ("git checkout -bfix-footer", None),
    ("git checkout -f -- src/app.py", None),
    ("git switch main", None),
    ("git switch -c fix-footer", None),
    ("find /tmp/build-42 -delete", None),
    ("find /private/tmp/scratch -name '*.log' -delete", None),
    ("find . -name '*.py'", None),
    ("find . -name '*.py' -exec grep -e -delete {} +", None),
    ("gh repo view owner/repo", None),
    ("gh pr merge 12 --squash --delete-branch", None),
    ("git push origin :main", "delete default branch"),
    ("git push origin :master", "delete default branch"),
    ("git push origin :refs/heads/main", "delete default branch"),
    ("git push origin :heads/main", "delete default branch"),
    ("git push --delete origin main", "delete default branch"),
    ("git push -d origin master", "delete default branch"),
    ("git push origin --delete feature-x main", "delete default branch"),
    ("git push --del origin refs/heads/main", "delete default branch"),
    ("git -C /some/repo push origin :main", "delete default branch"),
    ("env X=1 git push -d origin main", "delete default branch"),
    ("bash -c 'git push --delete origin main'", "delete default branch"),
    ("git update-ref -d refs/heads/main", "delete default branch"),
    ("git update-ref --no-deref -d refs/heads/master", "delete default branch"),
    ("git -C /some/repo update-ref -d refs/heads/main", "delete default branch"),
    ("git push --mirror origin", "push --mirror"),
    ("git push origin --mirror", "push --mirror"),
    ("git -C /some/repo push --mirror", "push --mirror"),
    ("bash -c 'git push --mirror origin'", "push --mirror"),
    ("git checkout -f main", "forced branch switch"),
    ("git checkout --force main", "forced branch switch"),
    ("git checkout -f", "forced branch switch"),
    ("git checkout -fb feature-x", "forced branch switch"),
    ("git -C /some/repo checkout -f master", "forced branch switch"),
    ("git switch -f main", "forced branch switch"),
    ("git switch --discard-changes main", "forced branch switch"),
    ("find . -delete", "find -delete"),
    ("find -delete", "find -delete"),
    ("find . -name '*.pyc' -delete", "find -delete"),
    ("find /tmp/a /srv -delete", "find -delete"),
    ("find /tmp -delete", "find -delete"),
    ("find . \\( -name a -o -name b \\) -delete", "find -delete"),
    ("env X=1 find . -delete", "find -delete"),
    ("bash -c 'find . -delete'", "find -delete"),
    ("cd /srv && find . -delete", "find -delete"),
    ("gh repo delete owner/repo --yes", "gh repo delete"),
    ("gh repo delete --yes owner/repo", "gh repo delete"),
    ("env GH_TOKEN=x gh repo delete owner/repo --yes", "gh repo delete"),
    ("bash -c 'gh repo delete owner/repo --yes'", "gh repo delete"),
    ("git push --prune origin main", None),
    ("git push --prune origin feature-x refs/heads/topic", None),
    ("git push --progress origin feature-x", None),
    ("git push --porcelain origin feature-x", None),
    ("git push --dry-run origin feature-x", None),
    ("git push --follow-tags origin main", None),
    ("git switch --detach main", None),
    ("git update-ref refs/heads/feature-x HEAD", None),
    ("gh api repos/owner/repo", None),
    ("gh api -X POST repos/owner/repo/issues -f title=DELETE", None),
    ("gh api --method=PATCH repos/owner/repo/issues/1", None),
    ("gh api repos/owner/repo/issues -f body=x --jq .id", None),
    ("git push --m origin", "push --mirror"),
    ("git push --mi origin", "push --mirror"),
    ("git checkout --f main", "forced branch switch"),
    ("git checkout --fo main", "forced branch switch"),
    ("git switch --f main", "forced branch switch"),
    ("git switch --di main", "forced branch switch"),
    ("git push --de origin main", "delete default branch"),
    ("git update-ref -d HEAD", "delete default branch"),
    ("git update-ref -d @", "delete default branch"),
    ("git update-ref --no-deref -d HEAD", "delete default branch"),
    ("git push --force-w origin main", "push --force-with-lease"),
    ("git push --force-i origin main", "push --force-with-lease"),
    ("git update-ref --stdin", "update-ref --stdin"),
    ("git update-ref --s", "update-ref --stdin"),
    ("git update-ref --std -z", "update-ref --stdin"),
    ("echo 'delete refs/heads/main' | git update-ref --stdin", "update-ref --stdin"),
    ("git -C /some/repo update-ref --stdin", "update-ref --stdin"),
    ("bash -c 'git update-ref --stdin < refs.txt'", "update-ref --stdin"),
    ("gh api -X DELETE repos/owner/repo", "gh api delete"),
    ("gh api -XDELETE repos/owner/repo", "gh api delete"),
    ("gh api -X=DELETE repos/owner/repo", "gh api delete"),
    ("gh api -iX DELETE repos/owner/repo", "gh api delete"),
    ("gh api -iXDELETE repos/owner/repo", "gh api delete"),
    ("gh api repos/owner/repo --method DELETE", "gh api delete"),
    ("gh api repos/owner/repo --method=delete", "gh api delete"),
    ("gh -X DELETE api repos/owner/repo/git/refs/heads/main", "gh api delete"),
    ("env GH_TOKEN=x gh api -X delete repos/owner/repo", "gh api delete"),
    ("bash -c 'gh api --method DELETE repos/owner/repo'", "gh api delete"),
    ("git push --prune", "push --prune"),
    ("git push --prune origin", "push --prune"),
    ("git push --pru origin", "push --prune"),
    ("git push origin --prune 'refs/heads/*:refs/heads/*'", "push --prune"),
    ("git push --prune origin :", "push --prune"),
    ("git push --prune --all origin", "push --prune"),
    ("git -C /some/repo push --prune origin", "push --prune"),
    ("git reset --har", "reset --hard"),
    ("git reset --h origin/main", "reset --hard"),
    ("git clean --forc", "clean -f"),
    ("git clean --f -d", "clean -f"),
    ("git branch --del --forc feature-x", "git branch -D"),
    ("git branch --d --forc feature-x", "git branch -D"),
    ("git worktree remove --forc ../old", "worktree remove --force"),
    ("git worktree remove --f ../old", "worktree remove --force"),
    ("git branch --del feature-x", None),
    ("git branch --format='%(refname)'", None),
    ("git reset --keep HEAD~1", None),
    ("git clean --dry-run", None),
    ("git push --prune --all origin main", "push --prune"),
    ("git push --prune --al origin main", "push --prune"),
    ("git push --prune origin --branches main", "push --prune"),
    ("git push --b --pru origin main", "push --prune"),
    ("git push --prune --recurse-submodules check origin", "push --prune"),
    ("git push --prune --recu no origin", "push --prune"),
    ("git push --prune --push-opt ci.skip origin", "push --prune"),
    ("git push --prune --rece git-receive-pack origin", "push --prune"),
    ("git push --prune --atomic origin main", None),
    ("git push --prune --recurse-submodules=check origin main", None),
    ("git push --all origin", None),
    ("gh api graphql -f query='mutation { deleteRef(input: {refId: \"x\"}) { clientMutationId } }'",
     "gh api graphql delete"),
    ("gh api graphql --raw-field=query='mutation { a: deleteIssue(input: {}) { x } }'", "gh api graphql delete"),
    ("gh api graphql -F query=@delete.graphql", "gh api graphql delete"),
    ("gh api graphql -F query=@-", "gh api graphql delete"),
    ("gh api graphql --input body.json", "gh api graphql delete"),
    ("gh api graphql --input=-", "gh api graphql delete"),
    ("gh api graphql -f query='query { viewer { login } }'", None),
    ("gh api graphql -f query='mutation { addComment(input: {}) { x } }'", None),
    ("git update-ref refs/heads/main 0000000000000000000000000000000000000000", "delete default branch"),
    ("git update-ref -m gone refs/heads/master 0000000000000000000000000000000000000000", "delete default branch"),
    ("git update-ref HEAD 0000000000000000000000000000000000000000", "delete default branch"),
    ("git update-ref refs/heads/feature-x 0000000000000000000000000000000000000000", None),
    ("git update-ref refs/heads/main HEAD 0000000000000000000000000000000000000000", None),
    ("git branch -d main", "delete default branch"),
    ("git branch --delete master", "delete default branch"),
    ("git branch -d feature main", "delete default branch"),
    ("git -C x branch -d master", "delete default branch"),
    ("git branch -d feature", None),
    ("git branch -dr origin/main", None),
    ("find $(pwd) -delete", "find -delete"),
    ("find $(git rev-parse --show-toplevel) -name '*.pyc' -delete", "find -delete"),
    ("find /tmp/build-42 -newer $(ls -t | head -1) -delete", None),
    ("find $(pwd) -name '*.py'", None),
    ("git push origin +HEAD:main", "push --force"),
    ("git -C /some/repo push --force origin main", "push --force"),
    ("env X=1 git push --force origin main", "push --force"),
    ('bash -c "git push --force origin main"', "push --force"),
    ('git reset --hard && echo $(echo ")")', "reset --hard"),
    ('rm -rf ~/code; n=$(grep -c ")" f)', "rm -rf"),
    ('n=$(grep -c ")" f)\ngit push --force origin main', "push --force"),
    ('n=$(grep -c ")" notes.txt); echo $n', None),
    ('find . -delete; n=$(grep -c ")" f)', "find -delete"),
    ('a=$(echo ")")\nfind . \\( -name a -o -name b \\) -exec rm -rf {} \\;\nb=$(echo ")")', "rm -rf"),
    ('a=$(echo ")")\nfind . \\( -name a -o -name b \\) -delete\nb=$(echo ")")', "find -delete"),
]

LEGACY_ALTERNATIVES = ["rm -rf", "git push.*--force", "drop table", "reset --hard", "git clean -f", "git branch -D"]


def rules(command: str) -> set[str]:
    return {denial.rule for denial in guard.check(command, CWD)}


def run_hook(payload: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True, check=False)


class BashGuardTableTest(unittest.TestCase):
    def test_table(self) -> None:
        for command, rule in CASES:
            with self.subTest(command=command):
                self.assertEqual(rules(command), {rule} if rule else set())

    def test_table_is_large_enough(self) -> None:
        self.assertGreaterEqual(len(CASES), 30)

    def test_every_legacy_pattern_still_denied(self) -> None:
        for alternative in LEGACY_ALTERNATIVES:
            with self.subTest(pattern=alternative):
                denied = [c for c, rule in CASES if rule and re.search(alternative, c, re.IGNORECASE)]
                self.assertTrue(denied, alternative)

    def test_every_denial_says_what_to_do(self) -> None:
        for command, rule in CASES:
            if rule:
                with self.subTest(command=command):
                    for denial in guard.check(command, CWD):
                        self.assertRegex(denial.reason, r"^Refused: ")
                        self.assertRegex(denial.reason, r"ask Kevin")

    def test_branch_capital_d_names_the_merged_only_command(self) -> None:
        reason = guard.check("git branch -D feature-x")[0].reason
        self.assertIn("`git branch -d` (merged only); if it refuses, ask Kevin", reason)


class AuditFalsePositiveRegressionTest(unittest.TestCase):
    def test_rg_pattern_with_git_branch_d_is_allowed(self) -> None:
        command = "rg -n 'git branch -d' docs/"
        self.assertTrue(guard.LEGACY_PATTERN.search(command))
        self.assertEqual(guard.check(command, CWD), [])


class HookProtocolTest(unittest.TestCase):
    def test_denied_command_prints_deny_decision(self) -> None:
        result = run_hook({"tool_name": "Bash", "tool_input": {"command": "git branch -D x"}, "cwd": CWD})
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(result.returncode, 0)
        self.assertEqual(decision["hookEventName"], "PreToolUse")
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("git branch -d", decision["permissionDecisionReason"])

    def test_allowed_command_prints_nothing(self) -> None:
        result = run_hook({"tool_name": "Bash", "tool_input": {"command": "git branch -d x"}, "cwd": CWD})
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_relative_rm_inside_tmp_uses_payload_cwd(self) -> None:
        result = run_hook({"tool_name": "Bash", "tool_input": {"command": "rm -rf build"}, "cwd": "/tmp/scratch"})
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_relative_rm_after_cd_out_of_tmp_is_denied(self) -> None:
        for command in ("cd /srv && rm -rf data", "cd ~/code/repo && rm -rf src", "cd /srv; rm -rf data"):
            with self.subTest(command=command):
                payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/private/tmp/scratch"}
                result = run_hook(payload)
                self.assertIn('"permissionDecision": "deny"', result.stdout)

    def test_cd_tracking_reaches_nested_shells_and_unreadable_destinations(self) -> None:
        cases = {
            "cd /srv && bash -c 'rm -rf data'": True,
            'eval "cd /srv" && rm -rf data': True,
            "cd /srv && echo $(rm -rf data)": True,
            "if cd /srv; then echo; fi; rm -rf data": True,
            "cd .. && cd .. && rm -rf data": True,
            "cd && rm -rf data": True,
            'cd "$HOME" && rm -rf data': True,
            "cd sub && rm -rf data": False,
            "bash -c 'cd /srv' && rm -rf data": False,
            "".join(f"cd d{number} && " for number in range(60)) + "rm -rf data": True,
        }
        for command, denied in cases.items():
            with self.subTest(command=command):
                payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/private/tmp/scratch"}
                result = run_hook(payload)
                self.assertEqual('"permissionDecision": "deny"' in result.stdout, denied)

    def assert_denied_from(self, cwd: str, commands: tuple[str, ...]) -> None:
        for command in commands:
            with self.subTest(command=command):
                result = run_hook({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd})
                self.assertIn('"permissionDecision": "deny"', result.stdout)

    def test_force_delete_after_a_shell_keyword_is_denied(self) -> None:
        commands = (
            "if true; then rm -rf data; fi",
            "for name in a; do rm -rf data; done",
            "! rm -rf data",
            "if false; then echo; else git reset --hard; fi",
            "if true; then bash <<'EOF'\nrm -rf data\nEOF\nfi",
            "then bash <<'EOF'\nrm -rf data\nEOF",
        )
        self.assert_denied_from("/srv", commands)

    def test_heredoc_to_ssh_has_an_unknown_directory(self) -> None:
        commands = ("ssh host <<'EOF'\nrm -rf data\nEOF", "ssh host bash <<'EOF'\nrm -rf data\nEOF")
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_env_and_sudo_chdir_out_of_tmp_is_denied(self) -> None:
        commands = (
            "env -C /srv rm -rf data",
            "env -C/srv rm -rf data",
            "env --chdir=/srv rm -rf data",
            "env -iC /srv rm -rf data",
            "sudo -D /srv rm -rf data",
            "sudo --chdir /srv rm -rf data",
            "sudo --chdir=/srv bash -c 'rm -rf data'",
        )
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_find_exec_outside_tmp_is_denied(self) -> None:
        commands = (
            "find /srv -name cache -exec rm -rf {} +",
            "find /tmp/a /srv -exec rm -rf {}/cache \\;",
            "find /srv -exec sh -c 'rm -rf {}' \\;",
            "find /srv -execdir rm -rf cache \\;",
            "find /srv -okdir rm -rf {} \\;",
        )
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_heredoc_shell_runs_in_the_chdir_of_its_prefix(self) -> None:
        commands = ("env -C /srv bash <<'EOF'\nrm -rf data\nEOF", "sudo -D /srv bash <<'EOF'\nrm -rf data\nEOF")
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_find_start_paths_after_flags_are_read_or_unknown(self) -> None:
        commands = (
            "find -- /srv -exec rm -rf {}/cache +",
            "find -LE /srv -execdir rm -rf cache +",
            "find -f /srv -execdir rm -rf cache +",
            "find -Hf /srv -execdir rm -rf cache +",
            "find -Z /srv -execdir rm -rf cache +",
            "find -f/srv -execdir rm -rf cache +",
        )
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_abbreviated_chdir_options_count(self) -> None:
        commands = (
            "env --chd=/srv rm -rf data",
            "env --c /srv rm -rf data",
            "sudo --chd /srv rm -rf data",
            "sudo --chdi=/srv rm -rf data",
            "sudo --ch=/tmp/a rm -rf data",
            "sudo --ch /tmp/a rm -rf data",
            "sudo --c rm -rf data",
        )
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_escaped_find_operators_do_not_hide_later_actions(self) -> None:
        commands = (
            "find /srv \\( -name x \\) -exec rm -rf {} +",
            "find . \\( -name a -o -name b \\) -exec echo {} \\; -exec rm -rf /srv/x \\;",
            "find /tmp/a -exec true \\; -exec rm -rf /srv \\;",
            "find /tmp/a -exec true ';' -exec rm -rf /srv \";\"",
            "find /srv '(' -name x ')' -execdir rm -rf cache \\;",
            "bash -c 'find /tmp/a -exec true \\; -exec rm -rf /srv +'",
        )
        self.assert_denied_from("/private/tmp/scratch", commands)

    def test_stricter_guard_still_allows_deletes_inside_tmp(self) -> None:
        commands = (
            "find . -name cache -exec rm -rf {} +",
            "find /tmp/scratch/a -execdir rm -rf {} +",
            "env -C sub rm -rf data",
            "find /tmp/scratch \\( -name a \\) -exec echo {} \\; -exec rm -rf {} +",
            "if true; then rm -rf data; fi",
        )
        for command in commands:
            with self.subTest(command=command):
                payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/private/tmp/scratch"}
                result = run_hook(payload)
                self.assertEqual(result.stdout, "")

    def test_unreadable_payload_prints_nothing(self) -> None:
        result = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, check=False)
        self.assertEqual((result.returncode, result.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
