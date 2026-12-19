#!/usr/bin/env python3
"""Create a deterministic source-artifact inventory (CycloneDX-like JSON)."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {"linux-master", "build_out", ".git", "__pycache__"}


def included(path):
    return not any(part in EXCLUDED for part in path.parts)


components = []
for base, directories, files in os.walk(ROOT):
    directories[:] = sorted(directory for directory in directories if directory not in EXCLUDED)
    for filename in sorted(files):
        path = Path(base, filename)
        if included(path.relative_to(ROOT)):
            content = path.read_bytes()
            components.append({
                "type": "file",
                "name": path.relative_to(ROOT).as_posix(),
                "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(content).hexdigest()}],
            })

document = {
    "bomFormat": "CycloneDX",
    "specVersion": "1.5",
    "serialNumber": "urn:uuid:astra-source-inventory",
    "version": 1,
    "metadata": {"component": {"type": "application", "name": "ASTRA OS"}},
    "components": components,
}
(ROOT / "build_out").mkdir(exist_ok=True)
(ROOT / "build_out" / "astra-source.sbom.json").write_text(
    json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
