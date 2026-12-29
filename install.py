#!/usr/bin/env python3
"""Build a deterministic zipapp, or run it without writing to the checkout."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
MODULES = ('CachyGlass','GlassPanel','GlassApps','GlassLens','GlassWindows',
           'IndigoGlass','IndigoCalm','IndigoNova')
ALLOWED = {'.py','.qml','.json','.svg','.png','.md'}


def pack(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        for name, blob in sorted(files.items()):
            if name.endswith('.py'):
                compile(blob, name, 'exec')
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, blob, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(out) as archive:
        if archive.testzip() is not None:
            raise ValueError('ZIP validation failed')
    return out.getvalue()


def sources(root):
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root)
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink {path}')
        if not path.is_file() or any(piece.startswith('.') for piece in rel.parts):
            continue
        if path.suffix in ALLOWED or rel.name == 'plasmarc' or rel.parent.as_posix() == 'assets/cursors':
            yield rel.as_posix(), path.read_bytes()


def build():
    code = dict(sources(ROOT / 'src'))
    main = dict(code)
    hashes = {}
    for name in MODULES:
        files = dict(sources(ROOT / 'modules' / name))
        if '__main__.py' not in files:
            raise ValueError('Incomplete module ' + name)
        files['paths6.py'] = code['paths6.py']
        if name in ('GlassLens','IndigoNova'):
            files['surface.py'] = code['surface.py']
        if name == 'CachyGlass':
            files['Indigo.png'] = (ROOT / 'modules/IndigoNova/assets/Indigo.png').read_bytes()
        blob = pack(files)
        main['kits/'+name+'.zip'] = blob
        hashes[name] = hashlib.sha256(blob).hexdigest()
    main['checksums.json'] = json.dumps(hashes, sort_keys=True).encode()
    for file in ('README.md', 'README.en.md', 'CREDITS.md', 'LICENSE', 'docs/panel.png'):
        path = ROOT / file
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f'Unexpected symlink {path}')
        main[file] = path.read_bytes()
    return pack(main)


def main(argv):
    if sys.version_info < (3,10):
        raise SystemExit('Python 3.10+ required')
    if argv == ['build']:
        out = ROOT/'dist'/'IndigoGlass.zip'
        out.parent.mkdir(exist_ok=True)
        if out.is_symlink() or out.parent.is_symlink():
            raise SystemExit('Unexpected symlink in dist')
        data = build()
        with tempfile.NamedTemporaryFile(dir=out.parent,delete=False) as f:
            f.write(data)
        Path(f.name).replace(out)
        print(out, hashlib.sha256(data).hexdigest())
        return 0
    with tempfile.TemporaryDirectory(prefix='indigo-') as work:
        app = Path(work)/'IndigoGlass.zip'
        app.write_bytes(build())
        return subprocess.call([sys.executable,'-I',str(app),*argv])


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
