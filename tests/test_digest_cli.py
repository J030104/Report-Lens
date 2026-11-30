"""AI-facing digest commands, real artifacts, and safe output publication."""
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

import pdfplumber
from reportlab.pdfgen import canvas

from reportlens.service import Service

ROOT = Path(__file__).resolve().parents[1]


def make_report(path, page_count, changed=False):
    document = canvas.Canvas(str(path), pagesize=(500, 650), invariant=1)
    for number in range(1, page_count + 1):
        document.drawString(40, 590, f"Unchanged chapter {number:02d}")
        document.drawString(40, 550, f"This is the original context of section {number:02d}.")
        document.drawString(40, 520, "Surrounding observations remain stable and available in the source report.")
        interval = "daily" if changed and number == 13 else "weekly"
        document.drawString(40, 480, f"Calibration interval is {interval}.")
        document.drawString(40, 440, f"The unchanged conclusion of chapter {number:02d} follows the measurement.")
        document.showPage()
    document.save()


class LinkCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attributes):
        if tag == "a":
            self.hrefs.extend(value for name, value in attributes if name == "href" and value)


class DigestCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = TemporaryDirectory(prefix="reportlens digest cli fixtures ")
        root = Path(cls.fixtures.name)
        cls.long_before = root / "before.pdf"
        cls.long_after = root / "after.pdf"
        make_report(cls.long_before, 20)
        make_report(cls.long_after, 20, changed=True)
        service = Service(root / "long-comparison")
        service.compare_files(cls.long_before, cls.long_after)
        cls.long_package = root / "long-comparison" / "pdf-comparison.reportlens"
        cls.unchanged_pdf = root / "unchanged.pdf"
        make_report(cls.unchanged_pdf, 5)
        service = Service(root / "unchanged-comparison")
        service.compare_files(cls.unchanged_pdf, cls.unchanged_pdf)
        cls.unchanged_package = root / "unchanged-comparison" / "pdf-comparison.reportlens"

    @classmethod
    def tearDownClass(cls):
        cls.fixtures.cleanup()

    def setUp(self):
        self.output = TemporaryDirectory(prefix="reportlens digest cli output ")
        self.addCleanup(self.output.cleanup)
        self.root = Path(self.output.name)

    def invoke(self, package, output, *arguments):
        # A digest consumes an existing package, so it must not need Git/TeX.
        empty_path = self.root / "no-external-tools"
        empty_path.mkdir(exist_ok=True)
        env = os.environ.copy()
        env["PATH"] = str(empty_path)
        return subprocess.run([sys.executable, "-m", "reportlens", "digest", str(package),
                               "--output", str(output), *arguments], cwd=ROOT, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)

    def test_long_report_json_is_concise_and_links_to_exact_originals(self):
        original_hash = hashlib.sha256(self.long_package.read_bytes()).hexdigest()
        destination = self.root / "review folder"
        result = self.invoke(self.long_package, destination, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["context_words"], 30)
        self.assertEqual(data["directory"], str(destination.resolve()))
        self.assertEqual(data["source_package"], str(self.long_package.resolve()))
        for key in ("pdf", "html", "manifest", "before_pdf", "after_pdf", "full_pdf"):
            self.assertTrue(Path(data[key]).is_absolute(), key)
            self.assertTrue(Path(data[key]).is_file(), key)
        manifest = json.loads(Path(data["manifest"]).read_text(encoding="utf-8"))
        self.assertEqual(manifest["format"], "reportlens-digest")
        self.assertEqual(data["summary"], manifest["summary"])
        self.assertGreater(data["summary"]["text_entries"], 0)
        self.assertEqual(data["summary"]["entries"], len(manifest["entries"]))
        with pdfplumber.open(data["pdf"]) as document:
            text = "\n".join(page.extract_text() or "" for page in document.pages)
            self.assertLess(len(document.pages), 20)
        self.assertIn("weekly", text)
        self.assertIn("daily", text)
        self.assertNotIn("Unchanged chapter 20", text)
        with ZipFile(self.long_package) as package:
            self.assertEqual(Path(data["before_pdf"]).read_bytes(), package.read("before.pdf"))
            self.assertEqual(Path(data["after_pdf"]).read_bytes(), package.read("after.pdf"))
            self.assertEqual(Path(data["full_pdf"]).read_bytes(), package.read("diff.pdf"))
        links = LinkCollector()
        links.feed(Path(data["html"]).read_text(encoding="utf-8"))
        linked_files = set()
        for href in links.hrefs:
            target = urlsplit(href)
            if target.path and not target.scheme:
                filename = unquote(target.path)
                self.assertTrue((destination / filename).is_file(), href)
                linked_files.add(filename)
        self.assertTrue({"before.pdf", "after.pdf", "full-diff.pdf"} <= linked_files)
        self.assertEqual(hashlib.sha256(self.long_package.read_bytes()).hexdigest(), original_hash)

    def test_no_change_package_has_explicit_empty_digest_at_context_boundaries(self):
        for context in (0, 100):
            with self.subTest(context=context):
                result = self.invoke(self.unchanged_package, self.root / f"unchanged-{context}",
                                     "--context-words", str(context), "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                data = json.loads(result.stdout)
                self.assertEqual(data["context_words"], context)
                self.assertEqual(data["summary"]["entries"], 0)
                for kind in ("text_entries", "visual_entries", "fallback_entries"):
                    self.assertEqual(data["summary"][kind], 0)
                with pdfplumber.open(data["pdf"]) as document:
                    text = "\n".join(page.extract_text() or "" for page in document.pages).lower()
                    self.assertLessEqual(len(document.pages), 2)
                self.assertTrue("no changes" in text or "no changed" in text, text)

    def test_legacy_package_without_full_diff_keeps_original_links(self):
        from reportlens.package import load_package, save_package
        extracted = self.root / "legacy-input"
        load_package(self.unchanged_package, extracted)
        (extracted / "diff.pdf").unlink()
        legacy = self.root / "legacy.reportlens"
        save_package(extracted, legacy)
        original = legacy.read_bytes()
        destination = self.root / "legacy-review"
        result = self.invoke(legacy, destination, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertIsNone(data["full_pdf"])
        self.assertFalse((destination / "full-diff.pdf").exists())
        manifest = json.loads(Path(data["manifest"]).read_text(encoding="utf-8"))
        self.assertTrue(any("no embedded full diff PDF" in note for note in manifest["notes"]))
        links = LinkCollector()
        links.feed(Path(data["html"]).read_text(encoding="utf-8"))
        linked_files = {urlsplit(href).path for href in links.hrefs if urlsplit(href).path}
        self.assertTrue({"before.pdf", "after.pdf"} <= linked_files)
        self.assertNotIn("full-diff.pdf", linked_files)
        self.assertEqual(legacy.read_bytes(), original)

    def test_existing_outputs_and_input_package_are_not_overwritten(self):
        existing_file = self.root / "existing-file"
        existing_file.write_bytes(b"User data must stay intact.")
        empty_directory = self.root / "empty"
        empty_directory.mkdir()
        nonempty_directory = self.root / "populated"
        nonempty_directory.mkdir()
        sentinel = nonempty_directory / "keep.txt"
        sentinel.write_bytes(b"User directory data.")
        original_package = self.long_package.read_bytes()
        for target in (existing_file, empty_directory, nonempty_directory, self.long_package):
            with self.subTest(target=target.name):
                result = self.invoke(self.long_package, target, "--json")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("new directory", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(existing_file.read_bytes(), b"User data must stay intact.")
        self.assertEqual(list(empty_directory.iterdir()), [])
        self.assertEqual(sentinel.read_bytes(), b"User directory data.")
        self.assertEqual(self.long_package.read_bytes(), original_package)

    def test_existing_symlink_output_is_rejected(self):
        target = self.root / "keep"
        target.mkdir()
        link = self.root / "linked-output"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Host does not permit symlink creation: {error}")
        result = self.invoke(self.long_package, link, "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(link.is_symlink())
        self.assertEqual(list(target.iterdir()), [])
        self.assertEqual(result.stdout, "")

    def test_invalid_context_is_actionable_and_writes_nothing(self):
        for context in ("-1", "101", "not-a-number"):
            with self.subTest(context=context):
                destination = self.root / "invalid-context"
                result = self.invoke(self.long_package, destination, "--context-words", context, "--json")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("0 to 100", result.stderr)
                self.assertFalse(destination.exists())

    def test_invalid_package_leaves_no_output_or_traceback(self):
        invalid = self.root / "broken.reportlens"
        invalid.write_bytes(b"This is not a ZIP package.")
        destination = self.root / "broken-result"
        result = self.invoke(invalid, destination, "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("valid .reportlens", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(destination.exists())
        self.assertEqual(invalid.read_bytes(), b"This is not a ZIP package.")

    def test_export_failure_does_not_publish_partial_folder(self):
        from reportlens.cli import _write_digest
        destination = self.root / "failed-review"
        original = self.long_package.read_bytes()
        with patch("reportlens.digest.export_digest_pdf", side_effect=RuntimeError("Synthetic export failure")):
            with self.assertRaisesRegex(RuntimeError, "Synthetic export failure"):
                _write_digest(self.long_package, destination, 30)
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.glob(".reportlens-digest-*")), [])
        self.assertEqual(self.long_package.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
