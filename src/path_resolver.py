# src/path_resolver.py
#
# Entities are published in shards: one set of files (.html, .ttl, .nt, .xml,
# .jsonld) holds every entity whose URI path falls in the same group. The
# grouping is one regular expression (SHARD_PATTERN) so that a PURL service
# such as w3id.org, which can only rewrite URLs with regexes, is able to
# compute the same grouping when it redirects an entity URI (see src/purl.py).

import re
from functools import lru_cache
from pathlib import Path
from typing import Tuple
from urllib.parse import quote, unquote, urlparse
from rdflib import URIRef
from src.settings import SHARD_PATTERN

FORMATS = ("html", "ttl", "nt", "xml", "jsonld")
FALLBACK_SHARD = "_root"


def uri_path(uri: URIRef) -> str:
    parts = [unquote(p) for p in urlparse(str(uri)).path.split("/")]
    return "/".join(p for p in parts if p not in ("", ".", "..") and "/" not in p and "\\" not in p)


def split_path(path: str) -> Tuple[str, str]:
    """
    Split a URI path into (shard, fragment): the shard names the files the
    entity lives in, the fragment identifies it inside the shard's HTML page.
    Paths the pattern does not match all go to one fallback shard.
    """
    match = re.fullmatch(SHARD_PATTERN, path)
    return match.groups() if match else (FALLBACK_SHARD, path)


@lru_cache(maxsize=4096)
def shard_of(uri: URIRef) -> Tuple[str, str]:
    return split_path(uri_path(uri))


def entity_href(uri: URIRef) -> str:
    """Site-relative link to an entity: its shard page plus its anchor."""
    shard, fragment = shard_of(uri)
    return f"{quote(shard)}.html#{quote(fragment)}"


def get_shard_output_files(shard: str, output_dir: Path) -> dict:
    return {ext: output_dir / f"{shard}.{ext}" for ext in FORMATS}
