# src/path_resolver.py
#
# Entities are published in shards: one set of files (.html, .ttl, .nt, .xml,
# .jsonld) holds every entity of a group. A PURL service such as w3id.org can
# only rewrite URLs with regular expressions, so a shard must be computable
# from an entity's URI path by a regex, with few rules whatever the graph.
#
# The build therefore chooses a *plan* from the data (see plan_shards):
#   - one base pattern from a fixed family (drop trailing segments, keep the
#     first characters of a segment, drop trailing digits), the one that gives
#     the fewest files with shards of at most `per_file` entities;
#   - for groups the pattern leaves too large, a few extra rules that split them
#     into alphabetical ranges, each described by a list of literal prefixes.
# The same plan drives the files the build writes, the redirect rules for the
# PURL service (src/purl.py) and the local resolver (resolver.py).

import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from itertools import groupby
from os.path import commonprefix
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
from urllib.parse import quote, unquote, urlparse, urlsplit
from rdflib import URIRef

FORMATS = ("html", "ttl", "nt", "xml", "jsonld")
FALLBACK_SHARD = "_root"
PLAN_FILE = "shards.json"

# One UTF-8 character that is not "/", for the byte-wise regexes of Apache.
_APACHE_CHAR = r"(?:[^/\x80-\xff]|[\xc0-\xff][\x80-\xbf]+)"


@dataclass
class Split:
    """Part of a group the base pattern leaves too large: its entities' fragments start with one of `prefixes`."""
    group: str            # the shard the base pattern gives
    prefixes: List[str]   # a prefix ending in "$" matches that exact fragment only
    shard: str


@dataclass
class Plan:
    name: str = "one per entity"
    pattern: str = r"(.+)()"          # Python regex over the URI path: (shard)(fragment)
    apache_pattern: str = r"(.+)()"   # the same over the bytes Apache sees
    splits: List[Split] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=1)

    @classmethod
    def from_json(cls, text: str) -> "Plan":
        data = json.loads(text)
        return cls(**{**data, "splits": [Split(**s) for s in data["splits"]]})


def _candidates() -> Iterable[Tuple[str, str, str]]:
    """The fixed family of base patterns: (name, Python regex, Apache regex)."""
    yield "one per entity", r"(.+)()", r"(.+)()"
    for k in (1, 2, 3):
        p = rf"(.+)/((?:[^/]+/){{{k - 1}}}[^/]+)"
        yield f"drop last {k} segment(s)", p, p
    for k in (0, 1, 2):
        for c in (1, 2, 3):
            tail = rf"([^/]*(?:/[^/]+){{{k}}})"
            yield (f"first {c} character(s) of segment {k + 1} from the end",
                   rf"((?:.*/)?[^/]{{1,{c}}}){tail}", rf"((?:.*/)?{_APACHE_CHAR}{{1,{c}}}){tail}")
    for d in (1, 2, 3, 4):
        p = rf"(.+)([0-9]{{{d}}})"
        yield f"drop last {d} digit(s)", p, p


_plan = Plan()


def set_plan(plan: Plan) -> None:
    global _plan, _compiled
    _plan = plan
    _compiled = re.compile(plan.pattern)
    shard_of.cache_clear()


def get_plan() -> Plan:
    return _plan


def load_plan(output_dir: Path) -> None:
    path = Path(output_dir) / PLAN_FILE
    set_plan(Plan.from_json(path.read_text(encoding="utf-8")) if path.exists() else Plan())


_compiled = re.compile(_plan.pattern)


def uri_path(uri: URIRef) -> str:
    """
    The decoded URI path, as a PURL server with AllowEncodedSlashes On sees
    it: an encoded slash (%2F, as in DOIs) separates segments like "/" does,
    a backslash (%5C) is an ordinary character. Parameters (;v=1) and the
    query (?doi=...) stay in it, so that URIs that differ only there get
    files of their own. PURL rules only see the path, not the query: such
    URIs are published but not redirected.
    """
    parts = urlsplit(str(uri))
    path = parts.path + (f"?{parts.query}" if parts.query else "")
    return "/".join(p for p in unquote(path).split("/") if p not in ("", ".", ".."))


def _matches(fragment: str, prefix: str) -> bool:
    return fragment == prefix[:-1] if prefix.endswith("$") else fragment.startswith(prefix)


def _base_split(path: str, compiled) -> Tuple[str, str]:
    """(shard, fragment) under a base pattern; unmatched paths go to the fallback shard."""
    match = compiled.fullmatch(path)
    if not match:
        return FALLBACK_SHARD, path
    shard = match.group(1)
    # "a/" would be written as the hidden file "a/.html": name it "a/_" instead.
    return (shard + "_" if shard.endswith("/") else shard), match.group(2)


def split_path(path: str) -> Tuple[str, str]:
    """
    Split a URI path into (shard, fragment): the shard names the files the
    entity lives in, the fragment identifies it inside the shard's HTML page.
    """
    shard, fragment = _base_split(path, _compiled)
    for split in _plan.splits:
        if split.group == shard and any(_matches(fragment, p) for p in split.prefixes):
            return split.shard, fragment
    return shard, fragment


@lru_cache(maxsize=4096)
def shard_of(uri: URIRef) -> Tuple[str, str]:
    """(shard, anchor). Hash URIs share their document's place; the anchor keeps them apart."""
    shard, fragment = split_path(uri_path(uri))
    hash_part = urlparse(str(uri)).fragment
    return shard, f"{fragment}#{hash_part}" if hash_part else fragment


def entity_href(uri: URIRef) -> str:
    """Site-relative link to an entity: its shard page plus its anchor."""
    shard, anchor = shard_of(uri)
    return f"{quote(shard)}.html#{quote(anchor)}"


def get_shard_output_files(shard: str, output_dir: Path) -> dict:
    return {ext: output_dir / f"{shard}.{ext}" for ext in FORMATS}


def _split_group(fragments: List[str], per_file: int) -> List[List[str]]:
    """
    Cut a sorted list of distinct fragments into consecutive (alphabetical)
    pieces of at most `per_file`, each described by literal prefixes: the
    leaves of a character trie, packed greedily in order.
    """
    leaves = []  # (prefixes, size), in sorted order

    def walk(prefix: str, items: List[str]) -> None:
        if len(items) <= per_file:
            leaves.append(([prefix], len(items)))
            return
        if items[0] == prefix:  # sorted: an exact match comes first
            leaves.append(([prefix + "$"], 1))
            items = items[1:]
        prefix = commonprefix(items)  # skip characters every item shares
        if len(items) <= per_file:
            leaves.append(([prefix], len(items)))
            return
        exact = [s for s in items if s == prefix]
        if exact:
            leaves.append(([prefix + "$"], 1))
        for _, group in groupby((s for s in items if s != prefix), key=lambda s: s[len(prefix)]):
            group = list(group)
            walk(prefix + group[0][len(prefix)], group)

    walk("", fragments)
    pieces, current, size = [], [], 0
    for prefixes, n in leaves:
        if current and size + n > per_file:
            pieces.append(current)
            current, size = [], 0
        current += prefixes
        size += n
    if current:
        pieces.append(current)
    return pieces


def plan_shards(paths: Iterable[str], per_file: int, max_extra_rules: int) -> Plan:
    """
    Choose how to group entities: shards of at most `per_file` entities
    (counting distinct URI paths), at most `max_extra_rules` extra rules.
    Among the plans whose shards are on average at least half full, the one
    with the fewest extra rules wins; if none is, the one with the fewest
    files. "One per entity" needs no extra rule, so a plan always exists.
    """
    # ponytail: tries every candidate on every path (about 20 regex passes);
    # sample the paths first if planning ever dominates the build time.
    paths = sorted(set(paths))
    half_full = 2 * -(-len(paths) // per_file)
    best = None
    for name, pattern, apache_pattern in _candidates():
        compiled = re.compile(pattern)
        groups: Dict[str, List[str]] = defaultdict(list)
        for path in paths:
            shard, fragment = _base_split(path, compiled)
            groups[shard].append(fragment)
        splits, files = [], 0
        for shard, fragments in groups.items():
            if len(fragments) <= per_file:
                files += 1
                continue
            pieces = _split_group(fragments, per_file)
            splits += [Split(shard, prefixes, f"{shard}~{i}") for i, prefixes in enumerate(pieces, 1)]
            files += len(pieces)
            if len(splits) > max_extra_rules:
                break
        if len(splits) > max_extra_rules:
            continue
        score = (0, len(splits), files) if files <= half_full else (1, files, len(splits))
        if best is None or score < best[0]:
            best = (score, Plan(name, pattern, apache_pattern, splits))
    return best[1]


if __name__ == "__main__":
    # Self-check: sequential numbers, slugs with odd characters, nesting, a crowded group.
    paths = [f"ex/item/{n}" for n in range(1, 2501)]
    paths += [f"ex/person/{s}" for s in ("d'este", "zoë", "a b", "a", "ab", "abc")]
    paths += ["ex/a", "ex/a/b", "ex/a/b/c"] + [f"ex/flat/x{n:05d}" for n in range(700)]
    plan = plan_shards(paths, per_file=100, max_extra_rules=50)
    set_plan(plan)
    sizes = defaultdict(int)
    for p in paths:
        sizes[split_path(p)[0]] += 1
    assert max(sizes.values()) <= 100, max(sizes.values())
    assert len({split_path(p) for p in paths}) == len(paths)
    assert len(plan.splits) <= 50
    print(plan.name, len(sizes), "shards,", len(plan.splits), "extra rules")
