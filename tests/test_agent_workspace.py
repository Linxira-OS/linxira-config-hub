from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
CLI = ROOT / "cli" / "linxira-config"
BASH = shutil.which("bash")
_WSL_BASH = None


def _is_wsl_bash():
    global _WSL_BASH
    if _WSL_BASH is None:
        _WSL_BASH = False
        if os.name == "nt" and BASH:
            version = subprocess.run(
                [BASH, "--version"], capture_output=True, text=True
            ).stdout
            _WSL_BASH = "linux-gnu" in version
    return _WSL_BASH


def _bash_path(path):
    """Path string usable by the bash executable that tests invoke."""
    text = Path(path).as_posix()
    if _is_wsl_bash() and len(text) >= 3 and text[1:3] == ":/":
        return "/mnt/" + text[0].lower() + text[2:]
    return text


class AgentWorkspaceTests(unittest.TestCase):
    @unittest.skipUnless(BASH, "bash is not available")
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp, True)
        self.home = self.temp / "home"
        self.home.mkdir()
        self.home_bash = _bash_path(self.home)
        self.runner = self.temp / "runner.sh"
        self.runner.write_text(
            "#!/bin/bash\n"
            'export HOME="$1"\n'
            "shift\n"
            'if [ "${1:-}" = "--restricted-path" ]; then\n'
            "    shift\n"
            '    self_bash=$(command -v bash)\n'
            '    d=$(mktemp -d)\n'
            '    ln -s "$(command -v dirname)" "$d/dirname"\n'
            '    PATH="$d" "$self_bash" "$@"\n'
            "    rc=$?\n"
            '    rm -rf "$d"\n'
            '    exit "$rc"\n'
            "fi\n"
            'exec bash "$@"\n',
            encoding="utf-8",
            newline="\n",
        )

    def run_cli(self, args, env=None, restricted_path=False):
        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        command = [
            BASH,
            _bash_path(self.runner),
            self.home_bash,
        ]
        if restricted_path:
            command.append("--restricted-path")
        command.extend([_bash_path(CLI), *args])
        return subprocess.run(
            command,
            cwd=ROOT,
            env=run_env,
            text=True,
            capture_output=True,
        )

    def test_status_json_lists_both_fixed_workspaces(self):
        result = self.run_cli(["agent", "status", "--json"])
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        workspaces = data["workspaces"]
        self.assertEqual(set(workspaces), {"system", "debug"})
        self.assertEqual(
            workspaces["system"]["path"], f"{self.home_bash}/Linxira/system"
        )
        self.assertEqual(
            workspaces["debug"]["path"], f"{self.home_bash}/Linxira/debug"
        )
        self.assertFalse(workspaces["system"]["exists"])
        self.assertFalse(workspaces["debug"]["exists"])

    def test_open_system_dry_run_creates_workspace_and_prints_argv(self):
        result = self.run_cli(["agent", "open", "system", "--dry-run"])
        self.assertEqual(result.returncode, 0, result.stderr)
        system_dir = self.home / "Linxira" / "system"
        system_path = f"{self.home_bash}/Linxira/system"
        self.assertTrue((system_dir / "INDEX.md").is_file())
        gitignore = (system_dir / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".agents/skills/", gitignore)
        self.assertIn(".zeta/sessions/", gitignore)
        self.assertIn("zetacode --cwd", result.stdout)
        self.assertIn(system_path, result.stdout)
        self.assertIn("--session-dir", result.stdout)
        self.assertIn(".zeta/sessions", result.stdout)
        self.assertIn("SKILL.md", result.stdout)
        self.assertIn("capabilities", result.stdout)

        status = self.run_cli(["agent", "status", "--json"])
        data = json.loads(status.stdout)
        self.assertTrue(data["workspaces"]["system"]["exists"])
        self.assertFalse(data["workspaces"]["debug"]["exists"])

    @unittest.skipUnless(BASH, "bash is not available")
    def test_open_debug_fails_when_linxira_crash_missing(self):
        result = self.run_cli(
            ["agent", "open", "debug", "--dry-run"], restricted_path=True
        )
        self.assertNotEqual(result.returncode, 0)
        output = result.stdout + result.stderr
        self.assertIn("linxira-crash-watch", output)
        self.assertIn("debug", output)

    @unittest.skipIf(os.name == "nt", "POSIX executable stub required")
    @unittest.skipUnless(BASH, "bash is not available")
    def test_open_debug_delegates_to_linxira_crash(self):
        bindir = self.temp / "bin"
        bindir.mkdir()
        log = self.temp / "crash-args.txt"
        stub = bindir / "linxira-crash"
        stub.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$FAKE_LOG\"\n",
            encoding="utf-8",
        )
        stub.chmod(0o755)
        result = self.run_cli(
            ["agent", "open", "debug", "--dry-run"],
            env={
                "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
                "FAKE_LOG": str(log),
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[:2], ["open", "--dry-run"])


if __name__ == "__main__":
    unittest.main()
