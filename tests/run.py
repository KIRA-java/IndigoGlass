"""Run in a non-root Linux session with Python and Node.js."""
import os
from pathlib import Path
import subprocess
import sys
import shutil
import hashlib
import zipfile

root=Path(__file__).resolve().parents[1]
if os.geteuid()==0 or not shutil.which("node"):
    sys.exit("The test suite requires Node.js and a non-root user.")


def run(*args):
    subprocess.run([sys.executable,*args],check=True,cwd=root)


run("install.py","build")
archive=root/"dist/IndigoGlass.zip"
digest=hashlib.sha256(archive.read_bytes()).digest()
run("install.py","build")
assert hashlib.sha256(archive.read_bytes()).digest()==digest
with zipfile.ZipFile(archive) as release:
    assert "docs/preview.png" not in release.namelist()
    for name in ("README.md", "README.en.md", "CREDITS.md", "LICENSE", "docs/panel.png"):
        assert release.read(name) == (root / name).read_bytes(), name
run(archive,"--help")
run("tests/settings_test.py",archive)
run("tests/dbus_test.py",archive)
run("tests/compatibility.py")
run("tests/session.py",archive)
print("All checks passed.")
