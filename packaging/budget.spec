# Build from the project folder:
#   uv run --project backend --group package pyinstaller packaging/budget.spec
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
backend = root / "backend"
sys.path.insert(0, str(backend))

a = Analysis(
    [str(backend / "app" / "desktop.py")],
    pathex=[str(backend)],
    datas=[(str(root / "frontend" / "dist"), "web")],
    # Parsers are found by looking in their folder, so PyInstaller cannot see the imports.
    hiddenimports=collect_submodules("app.parsers"),
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="Budget Dashboard", console=False, upx=False)
