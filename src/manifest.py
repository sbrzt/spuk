# src/manifest.py

import hashlib
import json
from pathlib import Path
from typing import Dict

MANIFEST_NAME = ".manifest.json"


def hash_templates(templates_dir: Path, config_path: Path) -> str:
    """What every page depends on: the templates and the config values they show."""
    digest = hashlib.sha1(Path(config_path).read_bytes())
    for path in sorted(Path(templates_dir).glob("**/*.html")):
        stat = path.stat()
        digest.update(f"{path.name}:{stat.st_mtime_ns}:{stat.st_size}".encode("utf-8"))
    return digest.hexdigest()


def hash_entity(entity, template_hash: str) -> str:
    digest = hashlib.sha1(template_hash.encode("utf-8"))
    lines = sorted(f"{s} {p} {o}" for s, p, o in entity.subject_triples + entity.object_triples)
    digest.update("\n".join(lines).encode("utf-8"))
    # The label may come from triples of other entities.
    digest.update((entity.label or "").encode("utf-8"))
    return digest.hexdigest()


def hash_shard(entities, template_hash: str) -> str:
    digest = hashlib.sha1()
    for entity in entities:
        digest.update(hash_entity(entity, template_hash).encode("utf-8"))
    return digest.hexdigest()


def load_manifest(output_dir: Path) -> Dict[str, str]:
    manifest_path = output_dir / MANIFEST_NAME
    if not manifest_path.exists():
        return {}
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_manifest(output_dir: Path, manifest: Dict[str, str]) -> None:
    (output_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, separators=(",", ":")), encoding="utf-8"
    )
