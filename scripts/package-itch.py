#!/usr/bin/env python3
"""Package a freshly built Vite dist directory for itch.io; do not deploy."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
import re

MAX_FILES = 1000
MAX_TOTAL = 500_000_000
MAX_FILE = 200_000_000
MAX_PATH = 240

def package(source: Path, target: Path):
    entry = source / "index.html"
    assets = source / "assets"
    if not entry.is_file() or not assets.is_dir():
        raise SystemExit("Expected a fresh Vite build: dist/index.html and dist/assets/")
    files = [entry] + sorted(p for p in assets.rglob("*") if p.is_file())
    if len(files) < 2:
        raise SystemExit("Missing compiled assets.")
    paths = [p.relative_to(source).as_posix() for p in files]
    if len(set(x.casefold() for x in paths)) != len(paths):
        raise SystemExit("Case-insensitive path collision.")
    if any(p.is_symlink() for p in files):
        raise SystemExit("Symlinks not permitted in build.")
    sizes = [p.stat().st_size for p in files]
    if len(files) > MAX_FILES or sum(sizes) > MAX_TOTAL or max(sizes) > MAX_FILE:
        raise SystemExit("Build exceeds itch.io HTML5 archive limits.")
    if any(len(x.encode("utf-8")) > MAX_PATH for x in paths):
        raise SystemExit("Build contains an excessively long path.")
    html = entry.read_text(encoding="utf-8")
    if re.search(r'''href=["']\./(?:\?|["'])''', html):
        raise SystemExit("Chapter navigation still targets a folder rather than index.html.")
    for path in re.findall(r'''(?:src|href)=["'](\./assets/[^"']+)["']''', html):
        if path[2:] not in paths:
            raise SystemExit(f"Missing referenced asset: {path}")
    for path in files:
        if path.suffix == ".js" and re.search(r'''["']\./\?(?:chapter|newgame)=''', path.read_text(encoding="utf-8")):
            raise SystemExit(f"Folder-based chapter navigation remains in {path.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path, name in zip(files, paths):
            archive.write(path, name)
    with ZipFile(target) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(paths):
            raise SystemExit("ZIP failed integrity validation.")
    print(f"Packaged {len(files)} files; {sum(sizes):,} bytes extracted; {max(sizes):,} bytes largest; ZIP {target.stat().st_size:,} bytes.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("dist"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/operation-bring-them-home-itch.zip"))
    args = parser.parse_args()
    package(args.source, args.output)
