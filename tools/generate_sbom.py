#!/usr/bin/env python3
"""Create a deterministic source-artifact inventory (CycloneDX-like JSON)."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {"linux-master", "build_out", ".git", "__pycache__", "chroot", "binary", "cache", ".build"}
EXCLUDED_PREFIXES = (
    "build/live-build/config/includes.chroot/opt/astra-src",
)


def included(rel_path):
    if any(part in EXCLUDED for part in rel_path.parts):
        return False
    posix = rel_path.as_posix()
    return not any(posix == prefix or posix.startswith(prefix + "/") for prefix in EXCLUDED_PREFIXES)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def generate_sbom():
    components = []
    for base, directories, files in os.walk(ROOT, followlinks=False):
        rel_base = Path(base).relative_to(ROOT)
        directories[:] = sorted(
            directory for directory in directories
            if included(rel_base / directory) and not Path(base, directory).is_symlink()
        )
        for filename in sorted(files):
            path = Path(base, filename)
            if path.is_symlink():
                continue
            rel = path.relative_to(ROOT)
            if included(rel) and path.is_file():
                components.append({
                    "type": "file",
                    "name": rel.as_posix(),
                    "hashes": [{"alg": "SHA-256", "content": sha256_file(path)}],
                })

    document = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": "urn:uuid:astra-source-inventory",
        "version": 1,
        "metadata": {"component": {"type": "application", "name": "ASTRA OS"}},
        "components": components,
    }
    out_dir = ROOT / "build_out"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "astra-source.sbom.json"
    out_path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out_path, len(components)


if __name__ == "__main__":
    out_path, count = generate_sbom()
    print(f"Wrote SBOM ({count} source files): {out_path}")
