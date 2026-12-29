from __future__ import annotations

import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from sloplib.guardregister import REGISTER_NAME, Guard, Removal, read_register
from sloplib.testoutcomes import Outcome, named_test_outcome

EXIT_OK = 0
EXIT_PROBLEMS = 1
GIT_DIRECTORY = ".git"
COPY_NAME = "repository"
OUTPUT_TAIL_LINES = 15
SLOP = "python3 tools/slopkit/slop.py"
DO_INSTEAD = (
    f"DO INSTEAD: put the guard back, or fix its test so that it fails when the guard is gone, then run "
    f"`{SLOP} guards` again. Never drop the entry from {REGISTER_NAME} to get through; "
    "the test must run in the command's output by name, so use the runner's verbose flag."
)


def _copy_repository(root: Path, holder: Path, leave_out: tuple[str, ...]) -> Path:
    left_out = {(root / relative).resolve() for relative in (GIT_DIRECTORY, *leave_out)}

    def ignored(directory: str, names: list[str]) -> list[str]:
        return [name for name in names if (Path(directory) / name).resolve() in left_out]

    copy = holder / COPY_NAME
    shutil.copytree(root, copy, symlinks=True, ignore=ignored)
    return copy


def _remove_guard(copy: Path, removal: Removal) -> str | None:
    target = (copy / removal.file).resolve()
    if not target.is_relative_to(copy.resolve()):
        return f"{removal.file} is a link that leads outside the copy, so the guard was left in place and nothing was run"
    if not target.is_file():
        return f"{removal.file} does not exist, so the guard text cannot be found"
    text = target.read_text(encoding="utf-8")
    found = text.count(removal.find)
    if found != 1:
        return f"the guard text is in {removal.file} {found} times, not exactly once"
    target.write_text(text.replace(removal.find, removal.replace), encoding="utf-8")
    return None


def _run(guard: Guard, copy: Path) -> tuple[int | None, str]:
    merged_output = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT}
    try:
        done = subprocess.run(
            shlex.split(guard.command), cwd=copy, text=True, check=False, timeout=guard.timeout_seconds, **merged_output
        )
    except subprocess.TimeoutExpired as error:
        printed = error.stdout if isinstance(error.stdout, str) else ""
        return None, printed + f"\ndid not finish in {guard.timeout_seconds} seconds\n"
    except (OSError, ValueError) as error:
        return None, f"could not start `{guard.command}`: {error}\n"
    return done.returncode, done.stdout


def _removed_guard_problem(guard: Guard, exit_code: int | None, outcome: Outcome) -> str | None:
    if exit_code is None:
        return f"`{guard.command}` did not run to the end, so nothing is known about {guard.test}"
    if outcome is Outcome.SKIPPED:
        return f"{guard.test} was skipped, so nothing checks this guard"
    if exit_code == 0:
        return f"`{guard.command}` passes with the guard removed"
    if outcome is not Outcome.FAILED:
        return (
            f"`{guard.command}` fails with the guard removed, "
            f"but {guard.test} is not among the failures ({outcome.value})"
        )
    return None


def _ran_problem(guard: Guard, exit_code: int | None, outcome: Outcome) -> str | None:
    if exit_code is None:
        return f"`{guard.command}` did not run to the end, so nothing is known about {guard.test}"
    if outcome is Outcome.SKIPPED:
        return f"{guard.test} was skipped, so nothing checks this guard"
    if outcome is Outcome.NOT_SEEN:
        return f"{guard.test} did not run: its name is not in the output of `{guard.command}`"
    return None


def guard_problem(root: Path, guard: Guard, leave_out: tuple[str, ...]) -> tuple[str | None, str]:
    with tempfile.TemporaryDirectory(prefix="slop-guard-") as holder:
        copy = _copy_repository(root, Path(holder), leave_out)
        if guard.removal is not None:
            not_removed = _remove_guard(copy, guard.removal)
            if not_removed is not None:
                return not_removed, ""
        exit_code, output = _run(guard, copy)
    outcome = named_test_outcome(output, guard.test)
    judge = _ran_problem if guard.removal is None else _removed_guard_problem
    return judge(guard, exit_code, outcome), output


def _print_problem(guard: Guard, problem: str, output: str) -> None:
    print(f"guard {guard.guard_id}: PROBLEM: {problem}")
    for line in output.splitlines()[-OUTPUT_TAIL_LINES:]:
        print(f"    {line}")


def run_guards(root: Path, only: list[str]) -> int:
    register = read_register(root)
    known = {guard.guard_id for guard in register.guards}
    unknown = sorted(set(only) - known)
    if unknown:
        print(f"slop guards: no guard named {', '.join(unknown)} in {REGISTER_NAME}")
        return EXIT_PROBLEMS
    chosen = [guard for guard in register.guards if not only or guard.guard_id in only]
    problems = 0
    for guard in chosen:
        problem, output = guard_problem(root, guard, register.leave_out)
        if problem is None:
            print(f"guard {guard.guard_id}: OK")
            continue
        problems += 1
        _print_problem(guard, problem, output)
    if problems:
        print(DO_INSTEAD)
    verdict = "FAIL" if problems else "PASS"
    print(f"slop guards: {verdict}, {len(chosen)} guard(s) checked, {problems} problem(s)")
    return EXIT_PROBLEMS if problems else EXIT_OK
