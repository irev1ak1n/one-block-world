"""Turns the per-version jars in build/versions into the release jars in dist/.

Two versions share a jar when their compiled classes are identical after remapping to intermediary names, so the
same bytes run on both. The shared jar's fabric.mod.json lists every Minecraft version it covers. Writes
dist/jars.json (version to jar name, used by the test tools) and dist/SHA256SUMS.txt.

    .\\gw.ps1 dist ; python tools/package.py
"""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILT = ROOT / "build" / "versions"
DIST = ROOT / "dist"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def class_hash(path):
    digest = hashlib.sha256()
    with zipfile.ZipFile(path) as jar:
        for name in sorted(jar.namelist()):
            if name.endswith(".class") or name.startswith("META-INF/jars/"):
                digest.update(name.encode())
                digest.update(jar.read(name))
    return digest.hexdigest()


def label(versions, order):
    if len(versions) == 1:
        return versions[0]
    indexes = [order.index(v) for v in versions]
    if indexes == list(range(indexes[0], indexes[0] + len(indexes))):
        return f"{versions[0]}-{versions[-1]}"
    return "+".join(versions)


def write_shared(source, target, versions, name):
    with zipfile.ZipFile(source) as jar, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
        for info in sorted(jar.infolist(), key=lambda i: i.filename):
            data = jar.read(info.filename)
            if info.filename == "fabric.mod.json":
                meta = json.loads(data)
                meta["version"] = name
                meta["depends"]["minecraft"] = versions[0] if len(versions) == 1 else versions
                data = (json.dumps(meta, indent=2) + "\n").encode()
            entry = zipfile.ZipInfo(info.filename, FIXED_TIME)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = info.external_attr
            out.writestr(entry, data)


def main():
    table = json.loads((ROOT / "versions.json").read_text(encoding="utf-8"))
    order = list(table)
    groups = {}
    for version in order:
        jar = BUILT / f"oneblock-1.0.0+mc{version}.jar"
        if not jar.exists():
            sys.exit(f"missing {jar}; run .\\gw.ps1 dist first")
        groups.setdefault(class_hash(jar), []).append(version)
    DIST.mkdir(exist_ok=True)
    for old in DIST.glob("oneblock-*.jar"):
        old.unlink()
    listing = {}
    sums = []
    for versions in groups.values():
        name = f"oneblock-1.0.0+mc{label(versions, order)}.jar"
        write_shared(BUILT / f"oneblock-1.0.0+mc{versions[0]}.jar", DIST / name, versions, name[len("oneblock-"):-len(".jar")])
        sums.append(f"{hashlib.sha256((DIST / name).read_bytes()).hexdigest()}  {name}")
        for version in versions:
            listing[version] = name
        print(f"{name}: {', '.join(versions)}")
    (DIST / "jars.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")
    (DIST / "SHA256SUMS.txt").write_text("\n".join(sorted(sums, key=lambda s: s.split("  ")[1])) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
