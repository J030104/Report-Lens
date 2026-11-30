# Portable builds

Build on the native target, with Python 3.11+ (release CI uses 3.13):

```sh
python -m pip install . pyinstaller==6.22.3
python packaging/build.py --platform macos-arm64
python packaging/smoke.py dist/ReportLens-0.3.0-macos-arm64.tar.gz
```

Use `macos-x64` on Intel Mac or `windows-x64` on x64 Windows.
On Intel Mac, build the current `cryptography` dependency with static OpenSSL
before installing the rest of the runtime (a C/Rust compiler and Homebrew
`openssl@3` are build-host requirements only):

```sh
export REPORTLENS_STATIC_OPENSSL_PREFIX="$(brew --prefix openssl@3)"
OPENSSL_STATIC=1 OPENSSL_DIR="$REPORTLENS_STATIC_OPENSSL_PREFIX" python -m pip install --no-cache-dir --force-reinstall --no-binary cryptography cryptography
```

The macOS packaging preflight checks `otool -L` and rejects a cryptography binding
that dynamically links `libssl` or `libcrypto`. Otherwise PyInstaller can combine
Python's older OpenSSL library and a newer source-built cryptography binding under
the same dylib filename, producing an import failure in the extracted executable.
This static build follows [cryptography's official macOS instructions](https://cryptography.io/en/latest/installation/#building-cryptography-on-macos)
and retains the current dependency version. It does not require OpenSSL on an
end user's computer. Keep `REPORTLENS_STATIC_OPENSSL_PREFIX` set for the build:
its `LICENSE.txt` and any `NOTICE*` files are copied to `licenses/OpenSSL-static`,
and its OpenSSL version and notice paths are recorded in `BUILD_INFO.json`.
The Intel archive smoke checks these files are present.

This is an onedir
PyInstaller bundle, not a Python-free source ZIP. `dist/` receives the archive;
`build/portable/` retains the corresponding folder for inspection. Mac tarballs
preserve the executable permissions and symlinks required by PyInstaller. Always
smoke-test the *extracted archive*, including in a path containing spaces.

When the host already has Git, `pdflatex`, `latexdiff` and Perl, also test real
native compilation from the extracted executable using public synthetic reports:

```sh
python packaging/native_smoke.py dist/ReportLens-0.3.0-macos-arm64.tar.gz --report output/packaging-native.json
```

This optional host check covers public garden prose/table/figure edits plus
changed and deleted deferred landscape figures, cache reuse, dirty-source
preservation, and opening/exporting the resulting package without external tools.
It is separate from the default portable CI smoke and uses host `pdfplumber`
only to inspect the resulting PDFs.

The smoke script removes Python-related environment variables and puts an empty
directory on PATH for PDF comparisons, all supported PDF-only export layouts,
existing native-LaTeX package viewing/export, HTTP resources/downloads, inline PDF bytes/disposition, token
checks and the AI JSON/present flow. Digest checks exercise changed/unchanged/native
packages, PDF/HTML/JSON outputs, offline links, overwrite refusal, authenticated
GUI exports, current-data refresh after present and immutable old sessions.
Its separate Git/PDF phase restores PATH to exercise Git snapshots and
caching in the frozen executable. The script does not automate browser controls,
installer security dialogs, or LaTeX compilation from the frozen executable.

`.github/workflows/build.yml` can be run manually before release. The release
workflow only accepts a tag matching `pyproject.toml`, runs the source/native
LaTeX tests, then all three build/smoke jobs, and publishes all three archives plus
checksums after every gate passes. Push `v0.3.0` to publish; for a manual retry,
select the same tag as the workflow ref. Do not reuse a published version tag.
If publication fails after draft creation, inspect the draft/assets before retry.

Licenses are copied from wheel metadata (including PDFium's bundled third-party
texts) plus the Python installation's license and CPython incorporated-software notices. `BUILD_INFO.json` records actual
versions, target, OS, source commit and whether the working tree was dirty. Build-only package notices may be included
for provenance. No private repository or report contents are bundled; only files
from `examples/public-demo` are copied.

macOS builds use PyInstaller's ad-hoc signature, not Apple Developer ID signing
or notarization; Windows executables are unsigned. A clean end-user browser
download can trigger OS approval dialogs even when CI/local smoke tests pass.

Primary packaging references: [PyInstaller spec files](https://pyinstaller.org/en/stable/spec-files.html),
[symlink and external-program precautions](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html),
and [GitHub runner labels](https://github.com/actions/runner-images).
