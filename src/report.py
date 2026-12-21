# src/report.py
#
# A JSON report of each full build, for evaluating SPUK: written to
# reports/<graph>_N<entities per file>_<time>.json (not versioned), one per
# run, so that runs over several graphs and shard sizes can be compared.
# The first keys are the figures of a results table; the rest give context.

import json
import os
import platform
import re
import resource
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import rdflib

from src.path_resolver import FORMATS, get_plan, get_shard_output_files
from src.purl import htaccess
from src.settings import DATASET, ENTITIES_PER_FILE, GRAPH_SOURCE, MAX_EXTRA_RULES, OUTPUT_DIR

REPORTS_DIR = Path("reports")
KB, MB = 1024, 1024 * 1024


def _size_mb(path: Path):
    return round(path.stat().st_size / MB, 2) if path.exists() else None


def _peak_mb(who) -> float:
    """Peak resident memory: kilobytes on Linux, bytes on macOS."""
    return round(resource.getrusage(who).ru_maxrss / (MB if sys.platform == "darwin" else KB), 1)


def _commit():
    try:
        return subprocess.run(
            ["git", "describe", "--always", "--dirty"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def build_report(builder, build_s: float, index_path: Path, output_dir: Path = OUTPUT_DIR) -> dict:
    plan = get_plan()
    stats = builder.stats
    source = GRAPH_SOURCE["file_path"] if GRAPH_SOURCE["type"] == "file" else GRAPH_SOURCE["sparql_endpoint"]
    entities = sorted(len(uris) for _, uris in builder.shards)
    largest = max(builder.shards, key=lambda shard: len(shard[1]))[0]
    sizes = {ext: [] for ext in FORMATS}
    for shard, _ in builder.shards:
        for ext, path in get_shard_output_files(shard, output_dir).items():
            sizes[ext].append(path.stat().st_size)
    site = [path.stat().st_size for path in output_dir.rglob("*") if path.is_file()]
    directives = htaccess(stats.uri_space).splitlines()
    rules = sum(line.startswith("RewriteRule") for line in directives)
    return {
        "graph": Path(source).name if GRAPH_SOURCE["type"] == "file" else source,
        "entities_per_file": ENTITIES_PER_FILE,
        "plan": plan.name,
        "extra_rules": len(plan.splits),
        "total_rules": rules,  # RewriteRule directives in w3id.htaccess, the extra ones included
        "shards": len(entities),
        "files": len(site),
        "output_mb": round(sum(site) / MB, 2),
        "largest_shard": entities[-1],
        "median_html_kb": round(statistics.median(sizes["html"]) / KB, 1),
        "median_turtle_kb": round(statistics.median(sizes["ttl"]) / KB, 1),
        "build_s": round(build_s, 2),
        # Peak of the main process. Shard workers are forked from it, so their
        # peak counts the pages they share with it: the two do not add up.
        "peak_memory_mb": _peak_mb(resource.RUSAGE_SELF),
        "peak_worker_memory_mb": _peak_mb(resource.RUSAGE_CHILDREN),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _commit(),
        "dataset_title": DATASET["title"],
        "input": {
            "source": GRAPH_SOURCE["type"],
            "location": str(source),
            "format": GRAPH_SOURCE["file_format"] if GRAPH_SOURCE["type"] == "file" else "turtle",
            "size_mb": _size_mb(Path(source)) if GRAPH_SOURCE["type"] == "file" else None,
            "sqlite_index_mb": _size_mb(index_path),
        },
        "graph_stats": {
            "triples": stats.total_triples,
            "entities": len(stats.unique_entities),
            "properties": len(stats.unique_properties),
            "classes": len(stats.unique_classes),
            "vocabularies": len(stats.unique_vocabularies),
            "distinct_subjects": stats.distinct_subjects,
            "distinct_objects": stats.distinct_objects,
            "distinct_literals": stats.distinct_literals,
            "blank_nodes": stats.distinct_blank_nodes,
            "linked_datasets": len({namespace for _, namespace in stats.link_counts}),
            "uri_space": stats.uri_space,
        },
        "max_extra_rules": MAX_EXTRA_RULES,
        "htaccess": {
            "rewrite_conditions": sum(line.startswith("RewriteCond") for line in directives),
            "kb": round(len("\n".join(directives).encode("utf-8")) / KB, 1),
        },
        "entities_per_shard": {
            "min": entities[0],
            "median": statistics.median(entities),
            "mean": round(statistics.mean(entities), 2),
            "largest_shard": largest,
            "fill_ratio": round(statistics.mean(entities) / ENTITIES_PER_FILE, 3),
            "full_shards": sum(n == ENTITIES_PER_FILE for n in entities),
        },
        "shard_files": {
            ext: {
                "files": len(values),
                "total_mb": round(sum(values) / MB, 2),
                "median_kb": round(statistics.median(values) / KB, 1),
                "max_kb": round(max(values) / KB, 1),
            }
            for ext, values in sizes.items()
        },
        "incremental": builder.shard_status,
        "timings_s": builder.timings,
        "environment": {
            "python": platform.python_version(),
            "rdflib": rdflib.__version__,
            "platform": platform.platform(),
            "cpus": os.cpu_count(),
        },
    }


def write_report(report: dict, reports_dir: Path = REPORTS_DIR) -> Path:
    reports_dir.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w.-]+", "-", report["graph"]).strip("-")
    stamp = report["timestamp"][:19].replace(":", "")
    path = reports_dir / f"{name}_N{report['entities_per_file']}_{stamp}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
