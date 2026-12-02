"""First-use input failures stay actionable, and the viewer can recover."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile

from PIL import Image
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from reportlens.compare import create_comparison
from reportlens.package import load_package, save_package
from reportlens.service import Service


ROOT = Path(__file__).resolve().parents[1]


class InputErrorTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.valid = self.root / "ordinary report.pdf"
        document = Canvas(str(self.valid), invariant=1)
        document.drawString(60, 700, "A valid report.")
        document.save()
        self.invalid = self.root / "invalid.pdf"
        self.invalid.write_bytes(b"An incomplete PDF download")
        self.bad_package = self.root / "damaged.reportlens"
        self.bad_package.write_bytes(b"An incomplete comparison download")

    def cli_failure(self, *arguments):
        result = subprocess.run([sys.executable, "-m", "reportlens", *map(str, arguments)],
                                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("ReportLens:", result.stderr)
        return result.stderr

    def test_compare_invalid_pdf_explains_how_to_retry(self):
        message = self.cli_failure("compare", "--before-pdf", self.invalid,
                                   "--after-pdf", self.valid, "--output", self.root / "review", "--json")
        self.assertIn("invalid.pdf", message)
        self.assertIn("valid PDF", message)
        self.assertIn("fresh copy", message)
        self.assertFalse((self.root / "review/latest.json").exists())

    def test_compare_password_pdf_explains_unlocked_copy(self):
        encrypted = self.root / "protected.pdf"
        document = Canvas(str(encrypted), encrypt=StandardEncryption("password", ownerPassword="owner"))
        document.drawString(60, 700, "A protected report.")
        document.save()
        message = self.cli_failure("compare", "--before-pdf", encrypted,
                                   "--after-pdf", self.valid, "--output", self.root / "review", "--json")
        self.assertIn("protected.pdf", message)
        self.assertIn("password", message.lower())
        self.assertIn("unlocked copy", message)

    def test_gui_startup_and_export_reject_damaged_downloads_cleanly(self):
        for action in ("gui", "export", "digest"):
            with self.subTest(action=action):
                arguments = [action, self.bad_package, "--output", self.root / action]
                if action == "gui":
                    arguments.append("--no-browser")
                message = self.cli_failure(*arguments)
                self.assertIn(".reportlens", message)
                self.assertIn("download", message.lower())

    def test_incomplete_package_is_rejected_before_extraction(self):
        with zipfile.ZipFile(self.bad_package, "w") as archive:
            archive.writestr("manifest.json", "{}")
        with self.assertRaisesRegex(ValueError, "download|fresh copy"):
            load_package(self.bad_package, self.root / "opened")
        self.assertFalse((self.root / "opened").exists())

    def test_damaged_package_metadata_is_actionable_before_extraction(self):
        for metadata in (b"not json", b"null", b"[]", b"\xff"):
            with self.subTest(metadata=metadata):
                with zipfile.ZipFile(self.bad_package, "w") as archive:
                    archive.writestr("manifest.json", "{}")
                    archive.writestr("checksums.json", metadata)
                    archive.writestr("before.pdf", self.valid.read_bytes())
                    archive.writestr("after.pdf", self.valid.read_bytes())
                with self.assertRaisesRegex(ValueError, "metadata|inventory"):
                    load_package(self.bad_package, self.root / "opened")
                self.assertFalse((self.root / "opened").exists())

    def test_viewer_service_recovers_after_invalid_package(self):
        comparison = self.root / "comparison"
        create_comparison(self.valid, self.valid, comparison)
        package = self.root / "good.reportlens"
        save_package(comparison, package)
        service = Service(self.root / "viewer")
        failed = service.execute(lambda: service.open_package(self.bad_package))
        failed.join(timeout=10)
        self.assertFalse(failed.is_alive())
        self.assertIn("download", service.state["error"].lower())
        self.assertFalse(service.state["busy"])
        recovered = service.execute(lambda: service.open_package(package))
        recovered.join(timeout=10)
        self.assertFalse(recovered.is_alive())
        self.assertIsNone(service.state["error"])
        self.assertEqual(service.manifest["summary"]["changed_pairs"], 0)
        self.assertEqual(service.state["message"], "Comparison ready")

    def test_valid_scan_with_unicode_filename_remains_supported(self):
        image = self.root / "scan.png"
        Image.new("RGB", (100, 100), "blue").save(image)
        scan = self.root / "掃描 report.pdf"
        document = Canvas(str(scan), invariant=1)
        document.drawImage(str(image), 60, 500, width=100, height=100)
        document.save()
        manifest = create_comparison(scan, scan, self.root / "scan review")
        self.assertEqual(manifest["summary"]["changed_pairs"], 0)
        self.assertEqual(manifest["pages"]["before"][0]["text"], "")


if __name__ == "__main__":
    unittest.main()
