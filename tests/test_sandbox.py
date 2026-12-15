import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sandbox


class SandboxTests(unittest.TestCase):
    def test_networkwatch_compatibility(self):
        plan = sandbox.resolve(sandbox.load_profile("networkwatch"), number="10")
        self.assertEqual(plan["sandbox"], "openshell-kilo-10")
        self.assertEqual(plan["provider"], "networkwatch-github-rw")
        self.assertEqual(plan["build"][4:7], ["networkwatch", "-t", "networkwatch-kilo:dev"])
        self.assertIn("postgres --version", plan["check"][-1])
        self.assertEqual(plan["create"], [
            "openshell", "sandbox", "create", "--name", "openshell-kilo-10",
            "--from", "networkwatch-kilo:dev", "--cpu", "3", "--memory", "6Gi",
            "--policy", str(sandbox.ROOT / "policy-v7.yaml"),
            "--env", "XDG_DATA_HOME=/sandbox/NetworkWatch/.local/share",
            "--env", "XDG_STATE_HOME=/sandbox/NetworkWatch/.local/state",
            "--env", "XDG_CONFIG_HOME=/sandbox/NetworkWatch/.config",
            "--driver-config-json", json.dumps({"docker": {"mounts": [
                {"type": "volume", "source": "networkwatch-kilo-data", "target": "/sandbox/NetworkWatch/.local", "read_only": False},
                {"type": "volume", "source": "networkwatch-kilo-config", "target": "/sandbox/NetworkWatch/.config/kilo", "read_only": False},
                {"type": "volume", "source": "networkwatch-omp-data", "target": "/sandbox/NetworkWatch/.omp", "read_only": False},
            ]}}), "--detach", "--", "sleep", "infinity",
        ])

    def test_exploratory_isolation(self):
        plan = sandbox.resolve(sandbox.load_profile("exploratory"), name="python-lab", cpu=4, memory="8Gi")
        self.assertEqual(plan["sandbox"], "explore-python-lab")
        self.assertIsNone(plan["provider"])
        self.assertFalse(plan["mounts"])
        self.assertNotIn("--driver-config-json", plan["create"])
        self.assertNotIn("postgres", plan["check"][-1])
        self.assertNotIn("NetworkWatch", str(plan))
        self.assertEqual(plan["create"][plan["create"].index("--cpu") + 1], "4")
        self.assertEqual(plan["create"][plan["create"].index("--memory") + 1], "8Gi")
        policy = sandbox.read_yaml(sandbox.ROOT / "policies/exploratory.yaml")
        self.assertEqual(policy["landlock"]["compatibility"], "hard_requirement")
        endpoints = [e["host"] for rule in policy["network_policies"].values() for e in rule["endpoints"]]
        self.assertFalse(any("github" in host for host in endpoints))

    def test_anthropic_exact_rule_in_both_policies(self):
        expected = {"name": "allow_api_anthropic_com_443",
                    "endpoints": [{"host": "api.anthropic.com", "port": 443}],
                    "binaries": [{"path": "/usr/local/bin/omp"}]}
        for path in ("policy-v7.yaml", "policies/exploratory.yaml"):
            policy = sandbox.read_yaml(sandbox.ROOT / path)
            self.assertEqual(policy["network_policies"][expected["name"]], expected)

    def test_invalid_arguments(self):
        profile = sandbox.load_profile("networkwatch")
        for value in ("0", "01", "-1", "1; echo unsafe", "a", "9" * 65):
            with self.subTest(value=value), self.assertRaises(sandbox.ConfigError):
                sandbox.resolve(profile, number=value)
        for kwargs in ({"name": "test"}, {"number": "1", "cpu": 0},
                       {"number": "1", "memory": "0Gi"}):
            with self.assertRaises(sandbox.ConfigError):
                sandbox.resolve(profile, **kwargs)
        for name in ("../networkwatch", "missing", "NetworkWatch"):
            with self.assertRaises(sandbox.ConfigError):
                sandbox.load_profile(name)

    def test_duplicate_yaml_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.yaml"
            path.write_text("name: first\nname: second\n")
            with self.assertRaises(sandbox.ConfigError):
                sandbox.read_yaml(path)

    def test_invalid_profile_fields(self):
        original = sandbox.load_profile("networkwatch")
        for field, value in (("policy", "../policy-v7.yaml"), ("workspace", "/"),
                             ("provider", "--bad"), ("volumes", [
                                 {"source": "one", "target": ".config"},
                                 {"source": "two", "target": ".config/kilo"}])):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "profiles").mkdir()
                (root / "policy-v7.yaml").write_text("version: 1\n")
                profile = copy.deepcopy(original)
                profile[field] = value
                (root / "profiles/networkwatch.yaml").write_text(sandbox.yaml.safe_dump(profile))
                with self.assertRaises(sandbox.ConfigError):
                    sandbox.load_profile("networkwatch", root)

    def test_dry_run_no_commands(self):
        with patch.object(sys, "argv", ["sandbox.py", "--number", "9", "--dry-run"]), \
             patch.object(sandbox, "execute") as execute, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(sandbox.main(), 0)
            execute.assert_not_called()
            self.assertEqual(json.loads(out.getvalue())["sandbox"], "openshell-kilo-9")

    def test_exploratory_execute_skips_provider_and_volumes(self):
        plan = sandbox.resolve(sandbox.load_profile("exploratory"), name="lab")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sandbox.os.environ, {"XDG_RUNTIME_DIR": tmp}), \
             patch.object(sandbox, "run") as run, patch.object(sandbox, "exists", return_value=False), \
             contextlib.redirect_stdout(io.StringIO()):
            sandbox.execute(plan)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(plan["create"], commands)
        self.assertFalse(any(c[:3] == ["docker", "volume", "create"] for c in commands))
        self.assertFalse(any(c[:4] == ["openshell", "sandbox", "provider", "attach"] for c in commands))

    def test_busy_volume_blocks_build(self):
        plan = sandbox.resolve(sandbox.load_profile("networkwatch"), number="10")
        def fake_run(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, stdout="owner\n")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sandbox.os.environ, {"XDG_RUNTIME_DIR": tmp}), \
             patch.object(sandbox, "run", side_effect=fake_run) as run, patch.object(sandbox, "exists", return_value=False), \
             contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(sandbox.ConfigError, "in use"):
                sandbox.execute(plan)
        self.assertNotIn(plan["build"], [call.args[0] for call in run.call_args_list])


if __name__ == "__main__":
    unittest.main()
