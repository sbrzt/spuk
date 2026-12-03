# src/settings.py

import tomllib
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config.toml"

with open(CONFIG_PATH, "rb") as _f:
    _cfg = tomllib.load(_f)

# --- Graph source configuration ---
_graph_source = _cfg["graph_source"]
GRAPH_SOURCE = {
    "type": _graph_source["type"],
    "file_path": Path(_graph_source["file_path"]),
    "file_format": _graph_source["file_format"],
    "sparql_endpoint": _graph_source["sparql_endpoint"],
}

# --- Output configuration ---
_output = _cfg["output"]
OUTPUT_DIR = Path(_output["output_dir"])
TEMPLATES_DIR = Path(_output["templates_dir"])
STATIC_DIR = Path(_output["static_dir"])
DOCUMENTATION_DIR = Path(_output["documentation_dir"])

# Where the site publishes the full dataset: the source file if it is inside
# static/, otherwise a dump the build writes.
BUILT_DUMP = "dump.nt"
DUMP_PATH = (
    GRAPH_SOURCE["file_path"].relative_to(STATIC_DIR).as_posix()
    if GRAPH_SOURCE["type"] == "file" and GRAPH_SOURCE["file_path"].is_relative_to(STATIC_DIR)
    else BUILT_DUMP
)

# --- Dataset description ---
_dataset = _cfg.get("dataset", {})
DATASET = {
    "title": _dataset.get("title", ""),
    "description": _dataset.get("description", ""),
    "creators": _dataset.get("creators", []),
    "version": _dataset.get("version", ""),
    "date": _dataset.get("date", ""),
    "license": _dataset.get("license", ""),
    "license_label": _dataset.get("license_label", "") or _dataset.get("license", ""),
    "modified": _dataset.get("modified", ""),
    "publisher": _dataset.get("publisher", ""),
    "sources": _dataset.get("sources", []),
    "subjects": _dataset.get("subjects", []),
    "keywords": _dataset.get("keywords", []),
    "uri_space": _dataset.get("uri_space", ""),
    "identifier": _dataset.get("identifier", ""),
    "contact_name": _dataset.get("contact_name", ""),
    "contact_email": _dataset.get("contact_email", ""),
    "contact_url": _dataset.get("contact_url", ""),
    "spatial": _dataset.get("spatial", []),
    "temporal_start": _dataset.get("temporal_start", ""),
    "temporal_end": _dataset.get("temporal_end", ""),
    "conforms_to": _dataset.get("conforms_to", []),
}

# --- Shard configuration ---
_shards = _cfg.get("shards", {})
ENTITIES_PER_FILE = _shards.get("entities_per_file", 100)
MAX_EXTRA_RULES = _shards.get("max_extra_rules", 50)
SITE_URL = _shards.get("site_url", "http://localhost:8000/")

# --- Modelling configuration ---
TYPE_PROPERTY = _cfg["modelling"]["type_property"]
LABEL_PATH = _cfg["modelling"].get("label_path", [])
CONTROLLED_VOCABULARY_PROPERTIES = _cfg["modelling"].get("controlled_vocabulary_properties", [])

# --- Overview page configuration ---
INDEX_CARDS = _cfg["index"]["cards"]
INDEX_CHARTS = _cfg["index"]["charts"]

# --- SPARQL queries configuration ---
PREDEFINED_QUERIES = _cfg["predefined_queries"]

# --- Data visualization configuration ---
N_OBJECTS = _cfg["data_viz"]["n_objects"]
MAX_ENTITY_ROWS = _cfg["data_viz"].get("max_entity_rows", 500)

# --- Query page configuration ---
QUERY_MAX_FILE_MB = _cfg.get("query", {}).get("max_file_mb", 20)

# --- Entity graph configuration ---
GRAPH_VIS_OPTIONS = _cfg["graph_vis_options"]

# --- Theme configuration ---
THEME = {
    "colors": _cfg["theme"]["colors"],
    "hero": _cfg["theme"]["hero"],
}
