"""First-run setup keeps installations local and starts the requested viewer."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import json
import os
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

spec = spec_from_file_location("source_bootstrap", Path(__file__).resolve().parents[1] / "packaging" / "source_bootstrap.py")
bootstrap = module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class SourceLauncherTests(TestCase):
    def fixture(self, root, installed=False):
        (root / "pyproject.toml").write_text('[project]\nname="report-lens"\nversion="0.4.0"\n')
        python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        python.parent.mkdir(parents=True)
        python.touch()
        if installed:
            identity = {"project": str(root), "pyproject_sha256": hashlib.sha256((root / "pyproject.toml").read_bytes()).hexdigest()}
            (root / ".venv" / "reportlens-source-install.json").write_text(json.dumps(identity))
        return python

    def test_first_launch_installs_locally_and_opens_blank_with_optional_demo(self):
        with TemporaryDirectory(prefix="reportlens clone ") as temporary:
            root = Path(temporary)
            python = self.fixture(root)
            with patch.object(bootstrap, "ROOT", root), patch.object(bootstrap.sys, "argv", ["launcher"]), \
                    patch.object(bootstrap.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                    patch.object(bootstrap.subprocess, "call", return_value=0) as call:
                with self.assertRaises(SystemExit) as result:
                    bootstrap.main()
            self.assertEqual(result.exception.code, 0)
            self.assertEqual(run.call_args_list[2].args[0], [str(python), "-m", "pip", "install", "-e", str(root)])
            arguments = call.call_args.args[0]
            self.assertEqual(arguments[:4], [str(python), "-m", "reportlens", "gui"])
            self.assertIn("--demo-package", arguments)
            self.assertNotIn(str(root / "examples" / "public-demo" / "garden-review.reportlens"), arguments[:4])
            self.assertTrue((root / ".venv" / "reportlens-source-install.json").is_file())

    def test_repeat_launch_does_not_require_pip_or_network(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root, installed=True)
            with patch.object(bootstrap, "ROOT", root), patch.object(bootstrap.sys, "argv", ["launcher", "report with spaces.reportlens"]), \
                    patch.object(bootstrap.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                    patch.object(bootstrap.subprocess, "call", return_value=0) as call:
                with self.assertRaises(SystemExit):
                    bootstrap.main()
            self.assertEqual(run.call_count, 1)
            self.assertEqual(call.call_args.args[0][3:5], ["gui", "report with spaces.reportlens"])

    def test_failed_install_is_not_recorded_as_ready(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root)
            with patch.object(bootstrap, "ROOT", root), patch.object(bootstrap.sys, "argv", ["launcher"]), \
                    patch.object(bootstrap.subprocess, "run", side_effect=[subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 0), subprocess.CalledProcessError(1, "pip")]):
                with self.assertRaises(subprocess.CalledProcessError):
                    bootstrap.main()
            self.assertFalse((root / ".venv" / "reportlens-source-install.json").exists())

    def test_existing_environment_without_pip_is_seeded_before_install(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            python = self.fixture(root)
            outcomes = [subprocess.CompletedProcess([], code) for code in (0, 1, 0, 0)]
            with patch.object(bootstrap, "ROOT", root), patch.object(bootstrap.sys, "argv", ["launcher"]), \
                    patch.object(bootstrap.subprocess, "run", side_effect=outcomes) as run, \
                    patch.object(bootstrap.subprocess, "call", return_value=0), \
                    patch.object(bootstrap.venv.EnvBuilder, "create") as create:
                with self.assertRaises(SystemExit) as result:
                    bootstrap.main()
            self.assertEqual(result.exception.code, 0)
            self.assertEqual(run.call_args_list[2].args[0], [str(python), "-m", "ensurepip", "--upgrade"])
            self.assertEqual(run.call_args_list[3].args[0], [str(python), "-m", "pip", "install", "-e", str(root)])
            self.assertTrue((root / ".venv" / "reportlens-source-install.json").is_file())
            create.assert_not_called()

    def test_failed_pip_seed_does_not_launch_or_mark_environment_ready(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root)
            outcomes = [subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 1),
                        subprocess.CalledProcessError(1, "ensurepip")]
            with patch.object(bootstrap, "ROOT", root), patch.object(bootstrap.sys, "argv", ["launcher"]), \
                    patch.object(bootstrap.subprocess, "run", side_effect=outcomes), \
                    patch.object(bootstrap.subprocess, "call") as launch:
                with self.assertRaises(subprocess.CalledProcessError):
                    bootstrap.main()
            launch.assert_not_called()
            self.assertFalse((root / ".venv" / "reportlens-source-install.json").exists())

    def test_incompatible_existing_environment_is_preserved(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            python = self.fixture(root)
            with patch.object(bootstrap, "ROOT", root), \
                    patch.object(bootstrap.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)), \
                    patch.object(bootstrap.venv.EnvBuilder, "create") as create:
                with self.assertRaisesRegex(RuntimeError, "Rename that .venv"):
                    bootstrap.main()
            self.assertTrue(python.exists())
            create.assert_not_called()
