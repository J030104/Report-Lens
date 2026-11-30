# PyInstaller onedir build: preserves normal CLI, web assets and PDF libraries.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files

project = Path(SPECPATH).parent
all_data = collect_data_files("reportlens") + collect_data_files("reportlab")
all_binaries = []
all_hidden = []
for package in ("pypdfium2", "pypdfium2_raw"):
    package_data, package_binaries, package_hidden = collect_all(package)
    all_data += package_data
    all_binaries += package_binaries
    all_hidden += package_hidden

a = Analysis([str(project / "packaging" / "entry.py")],
             pathex=[str(project)], binaries=all_binaries, datas=all_data,
             hiddenimports=all_hidden, hookspath=[], hooksconfig={},
             runtime_hooks=[], excludes=["tkinter"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="reportlens",
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
          console=True, disable_windowed_traceback=False, argv_emulation=False,
          target_arch=None, codesign_identity=None, entitlements_file=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="reportlens")
