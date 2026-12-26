from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "jonas-guard"))
sys.path.insert(0, str(ROOT / "hooks"))

import jonas_agent_block as block
import jonas_ssh_guard as hook

SSH = block.Process("/usr/bin/ssh", "ssh " + block.BRIDGE_ARGUMENTS)
MANTA = block.Process("/usr/bin/python3", "/usr/bin/python3 -B -m keg_config.client mcp")
CLAUDE = block.Process("/Apps/claude.app/Contents/MacOS/claude", "claude")
TERMINAL = block.Process("/Applications/iTerm.app/Contents/MacOS/iTerm2", "iTerm2")
AGENT = {"CLAUDECODE": "1"}


class Block(unittest.TestCase):
    def test_every_way_of_naming_jonas(self) -> None:
        for host in (*block.JONAS_NAMES, *block.JONAS_ADDRESSES, "workbench.keglab.dev", "JONAS.", "0xc0a8007e"):
            with self.subTest(host=host):
                self.assertTrue(block.should_block(host, AGENT, []))

    def test_other_hosts_are_untouched(self) -> None:
        for host in ("192.168.0.12", "github.com", "localhost"):
            with self.subTest(host=host):
                self.assertFalse(block.should_block(host, AGENT, [CLAUDE]))

    def test_kevin_terminal_is_untouched(self) -> None:
        self.assertFalse(block.should_block("192.168.0.126", {}, [SSH, TERMINAL]))

    def test_agent_ancestor_blocks_even_with_variables_unset(self) -> None:
        self.assertTrue(block.should_block("192.168.0.126", {}, [SSH, CLAUDE]))

    def test_manta_bridge_is_allowed(self) -> None:
        self.assertFalse(block.should_block("192.168.0.126", AGENT, [SSH, MANTA, CLAUDE]))

    def test_exemption_is_exact(self) -> None:
        other = block.Process("/usr/bin/ssh", SSH.command + "; id")
        shell = block.Process("/bin/bash", "bash -c something")
        cli = block.Process("/usr/bin/python3", "python3 -B -m keg_config.client deploy")
        spoof = block.Process("/bin/bash", "bash a.sh -m keg_config.client mcp")
        for chain in ([SSH, spoof], [other, MANTA], [SSH, shell, MANTA], [SSH, cli], [SSH]):
            with self.subTest(chain=chain):
                self.assertTrue(block.should_block("192.168.0.126", AGENT, chain))


class Hook(unittest.TestCase):
    def test_refused(self) -> None:
        for command in (
            "ssh root@192.168.0.126 id",
            "# don't\necho \"$(ssh root@jonas id)\"",
            "true \\\n# x\nssh root@jonas id",
            "(true)# don't\nssh root@jonas id",
            "echo $'a\\'b'\nssh root@jonas id",
            "scp a root@jonas:/tmp/",
            "docker --host ssh://root@100.95.89.116 ps",
            "DOCKER_HOST=ssh://root@192.168.0.126 docker ps",
            "bash -c 'ssh root@jonas.local id'",
            "ssh -F /dev/null -l root 192.168.0.126",
            "ssh -o ProxyCommand=none -l root jonas",
            "tailscale ssh root@jonas",
            "rsync -a x root@192.168.0.126:/tmp/",
            "true # note\nssh root@jonas id",
            "ssh \\\n  root@jonas id",
            "if true; then ssh root@jonas id; fi",
            "find . -exec scp {} root@jonas: ;",
            "ssh -vF /dev/null -oUser=root jonas",
            "bash <<'E'\nssh root@jonas id\nE",
        ):
            with self.subTest(command=command):
                self.assertTrue(hook.check(command))

    def test_allowed(self) -> None:
        for command in (
            "rg 'root@192.168.0.126' scripts",
            "git commit -m 'block root@jonas'",
            "ssh git@github.com",
            "curl https://workbench.keglab.dev",
            "env -i make",
            "git commit -m 'fix: thing\n\nrefuses ssh root@jonas' && git push",
            "# don't\necho '{\"command\":\"ssh root@192.168.0.126 id\"}'",
            "ssh -J bastion me@jonas.local",
            "ssh otherhost 'echo root@jonas'",
            "docker run -e CONTACT=root@tower img",
            "cat <<'E' > notes.sh\nssh root@192.168.0.126\nE",
        ):
            with self.subTest(command=command):
                self.assertFalse(hook.check(command))


class RealSsh(unittest.TestCase):
    def test_installed_config(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "config"
            (Path(folder) / "extra").write_text("Host kept\n  HostName example.org\n")
            config.write_text(f"Include {folder}/extra\n")
            for _ in range(2):
                subprocess.run([str(ROOT / "jonas-guard/install.sh"), folder], check=True, capture_output=True)
            ssh = shutil.which("ssh") or "/usr/bin/ssh"

            def resolved(target: str, agent: bool, path: Path = config) -> str:
                environment = {k: v for k, v in os.environ.items() if k not in block.AGENT_VARIABLES}
                if agent:
                    environment["CLAUDECODE"] = "1"
                return subprocess.run(
                    [ssh, "-G", "-F", str(path), target], env=environment, capture_output=True, text=True, check=True
                ).stdout

            self.assertIn("\nproxycommand ", resolved("root@192.168.0.126", agent=True))
            self.assertIn("\nproxycommand ", resolved("root@jonas", agent=True))
            own = Path(folder) / "own"
            own.write_text(config.read_text() + "Host *\n  ProxyCommand /usr/bin/nc %h %p\n")
            self.assertIn("Refused", resolved("root@jonas", agent=True, path=own))
            self.assertNotIn("\nproxycommand ", resolved("git@192.168.0.126", agent=True))
            self.assertIn("hostname example.org", resolved("kept", agent=True))
            (Path(folder) / "alias").write_text(config.read_text() + "Host nas\n  HostName 192.168.0.126\n  User root\n")
            self.assertIn("\nproxycommand ", resolved("nas", agent=True, path=Path(folder) / "alias"))
            self.assertEqual(1, config.read_text().count("Match final user root"))
            self.assertEqual(1, config.read_text().count("Match user root"))


if __name__ == "__main__":
    unittest.main()
