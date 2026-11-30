"""Optional frozen-app native LaTeX checks using only public synthetic reports.

Requires the existing PDF inspection dependency plus installed Git, pdflatex,
latexdiff and Perl. This is a host test, not a bundled runtime requirement for
viewing packages. Invoke after packaging/build.py and the ordinary smoke.py.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

import pdfplumber

from smoke import check_gui, require

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    archive = args.archive.resolve()
    for tool in ("git", "pdflatex", "latexdiff", "perl"):
        require(shutil.which(tool), f"Native smoke requires installed {tool}")
    report = {"timestamp": datetime.now(timezone(timedelta(hours=8))).isoformat(),
              "archive": archive.name,
              "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
              "checks": []}
    with tempfile.TemporaryDirectory(prefix="reportlens native frozen ") as temp:
        root = Path(temp)
        if archive.name.endswith(".tar.gz"):
            with tarfile.open(archive) as contents:
                contents.extractall(root, filter="data")
        else:
            with zipfile.ZipFile(archive) as contents:
                contents.extractall(root)
        bundle = next(path for path in root.iterdir() if path.is_dir())
        binary = bundle / ("reportlens.exe" if os.name == "nt" else "reportlens")
        report["build"] = json.loads((bundle / "BUILD_INFO.json").read_text())
        deferred = r'''\documentclass{article}
\usepackage{afterpage,pdflscape}
\begin{document}\section{Deferred visual}
Unchanged surrounding prose.
\afterpage{\begin{landscape}\begin{figure}[p]
\centering\rule{30mm}{10mm}\caption{CAPTION}\label{fig:deferred}
\end{figure}\end{landscape}}
Figure~\ref{fig:deferred} remains numbered once.
\end{document}'''
        visual = (r'\afterpage{\begin{landscape}\begin{figure}[p]'
                  r'\centering\rule{180mm}{10mm}\caption{Complete removed wide view}'
                  r'\end{figure}\end{landscape}}')
        removal = (r'\documentclass{article}\usepackage{afterpage,pdflscape}'
                   r'\begin{document}Stable surrounding prose.BLOCK\end{document}')
        scenarios = [
            ("garden", (bundle / "public-demo" / "latex-before.tex").read_text(),
             (bundle / "public-demo" / "latex-after.tex").read_text(),
             ("Complete daily measurement workflow", "Invented measurements", "Changed places")),
            ("deferred-changed", deferred.replace("CAPTION", "Original complete view"),
             deferred.replace("CAPTION", "Revised complete view"),
             ("Original complete view", "Revised complete view", "Figure 1 remains numbered once.")),
            ("deferred-deleted", removal.replace("BLOCK", visual), removal.replace("BLOCK", ""),
             ("Complete removed wide view", "BEFORE / removed - complete object")),
        ]
        for name, before, after, phrases in scenarios:
            fixture = root / name
            repo = fixture / "source"
            repo.mkdir(parents=True)
            def git(*arguments):
                return subprocess.run(["git", "-C", str(repo), *arguments], check=True,
                                      capture_output=True, text=True).stdout.strip()
            git("init", "--quiet")
            git("config", "user.name", "ReportLens Native Smoke")
            git("config", "user.email", "native-smoke@example.invalid")
            for label, source in (("before", before), ("after", after)):
                (repo / "report.tex").write_text(source, encoding="utf-8")
                git("add", "report.tex")
                git("commit", "--quiet", "-m", label)
            dirty_source = after + "\n% Uncommitted text must remain untouched.\n"
            (repo / "report.tex").write_text(dirty_source, encoding="utf-8")
            (repo / "untracked.txt").write_text("Keep this synthetic user note.\n")
            status = git("status", "--porcelain")
            config = fixture / "repository.json"
            config.write_text(json.dumps({"repository": str(repo), "source": "report.tex",
                                          "output_directory": str(fixture / "output")}), encoding="utf-8")
            command = [str(binary), "compare", "--config", str(config), "--json"]
            def compare():
                result = subprocess.run(command, cwd=fixture, capture_output=True, text=True,
                                        encoding="utf-8", timeout=180)
                require(result.returncode == 0, f"Native frozen {name} failed: {result.stderr}")
                return json.loads(result.stdout)
            result = compare()
            pdf = Path(result["pdf"])
            package = Path(result["package"])
            data = pdf.read_bytes()
            manifest = json.loads(Path(result["manifest"]).read_text())
            require(manifest["pdf_export"]["layout"] == "latex", "Native layout was not generated")
            with pdfplumber.open(pdf) as document:
                text = "\n".join(page.extract_text() or "" for page in document.pages)
                pages = len(document.pages)
                rotated = any(page.rotation == 90 for page in document.pages)
            for phrase in phrases:
                require(phrase in text, f"{name}: missing complete native content: {phrase}")
            require("REPORTLENSOBJECT" not in text and "??" not in text, f"{name}: unresolved native output")
            if name.startswith("deferred"):
                require(rotated, f"{name}: landscape rotation was lost")
            package_mtime = package.stat().st_mtime_ns
            cached = compare()
            require(cached["package"] == str(package) and package.stat().st_mtime_ns == package_mtime,
                    f"{name}: cached package was rewritten")
            require(pdf.read_bytes() == data, f"{name}: cached PDF changed")
            require(git("status", "--porcelain") == status, f"{name}: source Git status changed")
            require((repo / "report.tex").read_text() == dirty_source, f"{name}: dirty source was changed")
            exported = fixture / "reexported.pdf"
            env = os.environ.copy()
            empty = fixture / "empty-path"
            empty.mkdir()
            env["PATH"] = str(empty)
            for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
                env.pop(key, None)
            exported_result = subprocess.run([str(binary), "export", str(package), "--output", str(exported)],
                                             cwd=fixture, capture_output=True, text=True, env=env, timeout=60)
            require(exported_result.returncode == 0, f"{name}: native package export failed without external tools")
            require(exported.read_bytes() == data, f"{name}: embedded native PDF changed during export")
            check_gui(binary, package, fixture / "package-viewer", env)
            report["checks"].append({"fixture": name, "result": "passed", "pdf_pages": pages,
                                     "landscape_present": rotated,
                                     "checks": ["frozen-native-compile", "complete-content", "cache",
                                                "dirty-source-preserved", "portable-export-byte-identical",
                                                "viewer-and-present-without-tools"]})
            print(f"PASS frozen native LaTeX: {name} ({pages} pages)")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: real Git/TeX/latexdiff/Perl from frozen executable; public synthetic fixtures only.")


if __name__ == "__main__":
    main()
