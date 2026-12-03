# src/html_renderer.py

import os
import re
import json
import colorsys
import hashlib
import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path, PurePosixPath
from rdflib import URIRef, Literal, RDF
from rdflib.graph import Graph
from typing import List, Dict, Any
from src.entity_model import Entity
from src.stats_collector import make_shortener
from urllib.parse import quote
from src.path_resolver import entity_href
from src.void import DATASET_FILE, DESCRIPTION_FILE, FORMATS
from src.settings import (
    DATASET,
    DUMP_PATH,
    GRAPH_VIS_OPTIONS,
    GRAPH_SOURCE,
    MAX_ENTITY_ROWS,
    PREDEFINED_QUERIES,
    QUERY_MAX_FILE_MB,
    STATIC_DIR,
    THEME
)


def entity_citation(label: str | None, type_label: str | None) -> str:
    """How to cite an entity, up to its IRI: Creators (Year): Label [type]. In: Dataset, version."""
    year = f"({str(DATASET['date'])[:4]})" if DATASET["date"] else ""
    version = f"version {DATASET['version']}" if DATASET["version"] else ""
    head = " ".join(filter(None, ["; ".join(DATASET["creators"]), year]))
    title = " ".join(filter(None, [label, f"[{type_label}]" if type_label else ""]))
    source = ", ".join(filter(None, [DATASET["title"], version, DATASET["identifier"]]))
    body = " ".join(f"{part}." for part in (title, source and f"In: {source}") if part)
    return f"{head}: {body}" if head else body


class HTMLRenderer:

    def __init__(self, templates_path: Path, site_root: Path, docs_pages: List[Dict[str, str]] = None):
        self.env = Environment(
            loader=FileSystemLoader(str(templates_path)),
            autoescape=select_autoescape(["html"]),
            auto_reload=True
        )
        self.env.globals["theme"] = THEME
        self.env.globals["dataset"] = DATASET
        self.env.globals["theme_hsl"] = {
            name: self._hex_to_hsl(value) for name, value in THEME["colors"].items()
        }
        self.env.globals["asset_version"] = self._compute_asset_version()
        self.site_root = site_root.resolve()
        self.docs_pages = docs_pages or []

    @staticmethod
    def _hex_to_hsl(hex_color: str) -> Dict[str, str]:
        hex_color = hex_color.lstrip("#")
        r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        return {"h": f"{h * 360:.0f}deg", "s": f"{s * 100:.0f}%", "l": f"{l * 100:.0f}%"}

    @staticmethod
    def _compute_asset_version() -> str:
        digest = hashlib.sha1()
        for path in sorted([*STATIC_DIR.glob("css/*"), *STATIC_DIR.glob("js/*")]):
            digest.update(path.read_bytes())
        return digest.hexdigest()[:10]

    def render_index(self, cards, charts, quality=()) -> str:
        return self.env.get_template("index.html").render(
            title="Index",
            cards=cards,
            charts=charts,
            quality=quality,
            formats=[name.replace("_", "/") for name in FORMATS],
            dump_path=DUMP_PATH,
            dataset_file=DATASET_FILE,
            description_file=DESCRIPTION_FILE,
            base_url="",
            docs_pages=self.docs_pages
        )
    
    def render_query(self) -> str:
        is_endpoint = GRAPH_SOURCE["type"] == "sparql"
        data_source = GRAPH_SOURCE["sparql_endpoint"] if is_endpoint else DUMP_PATH
        too_big = (
            not is_endpoint
            and Path(GRAPH_SOURCE["file_path"]).stat().st_size > QUERY_MAX_FILE_MB * 1024 * 1024
        )
        return self.env.get_template("query.html").render(
            title="Query Interface",
            data_source=data_source,
            data_source_too_big=too_big,
            data_source_is_endpoint=is_endpoint,
            queries=PREDEFINED_QUERIES,
            base_url="",
            docs_pages=self.docs_pages
        )

    def render_shard(self, shard: str, entities: List[Entity]) -> str:
        """One page for all the entities of a shard; CSS shows only the one the URL fragment names."""
        base_url = "../" * shard.count("/")
        shorten = make_shortener(entities[0].graph)
        html = self.env.get_template("entity.html").render(
            title=shard,
            shard=shard,
            shard_file=quote(shard.rsplit("/", 1)[-1]),
            entities=[self._entity_context(entity, base_url, shorten) for entity in entities],
            base_url=base_url,
            docs_pages=self.docs_pages,
            graph_options=GRAPH_VIS_OPTIONS,
            max_rows=MAX_ENTITY_ROWS
        )
        # ponytail: drops line indentation only (a third of the page), no real
        # minifier. Fine while entity.html has no <pre>; exclude it if one is added.
        return re.sub(r"\n\s+", "\n", html)

    def _entity_context(self, entity: Entity, base_url: str, shorten) -> Dict[str, Any]:
        related_uris = set(entity.get_related_entities())
        types = [(t, shorten(t)) for t in entity.types]
        # A hub entity can have millions of triples: the page shows the first
        # MAX_ENTITY_ROWS each way, the RDF files always hold all of them.
        outgoing = entity.subject_triples[:MAX_ENTITY_ROWS]
        incoming = entity.object_triples[:MAX_ENTITY_ROWS]
        return {
            "entity": entity,
            "anchor": quote(entity.fragment),
            "types": types,
            "citation": entity_citation(entity.label, types[0][1] if types else None),
            "property_object_pairs": self._format_entity_triples(
                [(p, o) for _, p, o in outgoing], related_uris, "out", base_url, shorten
            ),
            "subject_property_pairs": self._format_entity_triples(
                [(s, p) for s, p, _ in incoming], related_uris, "in", base_url, shorten
            ),
            "graph_data": self._get_entity_graph_data(outgoing + incoming, shorten),
        }

    def render_entities(self) -> str:
        return self.env.get_template("entities.html").render(
            title="Entities",
            base_url="",
            docs_pages=self.docs_pages
        )

    def render_documentation_page(self, title: str, markdown_text: str, base_url: str = "") -> str:
        html_content = markdown.markdown(markdown_text, extensions=["fenced_code", "tables"])
        template = self.env.get_template("documentation.html")
        return template.render(
            title=title, 
            content=html_content, 
            base_url=base_url,
            docs_pages=self.docs_pages
        )

    
    def _get_entity_graph_data(self, graph, shorten) -> Dict[str, Any]:
        nodes = {}
        edges = []
        for s, p, o in graph:
            for node in [s, o]:
                node_id = str(node)
                if isinstance(node, URIRef) and node_id not in nodes:
                    nodes[node_id] = {
                        "id": node_id,
                        "label": shorten(node_id),
                        "title": node_id,
                        "shape": "ellipse"
                    }
                elif isinstance(node, Literal) and node_id not in nodes:
                    nodes[node_id] = {
                        "id": node_id,
                        "label": node_id,
                        "title": node_id,
                        "shape": "box",
                        "color": "#DDEEFF"
                    }
            edges.append({
                "from": str(s),
                "to": str(o),
                "label": shorten(p),
                "arrows": "to"
            })
        return {
            "nodes": list(nodes.values()),
            "edges": edges
        }


    def _format_entity_triples(self, pairs, related_uris, direction, base_url, shorten):
        formatted = []
        for a, b in pairs:
            if str(a if direction == "out" else b) == str(RDF.type):
                continue
            uri = b if direction == "out" else a
            is_uri = isinstance(uri, URIRef)
            uri_str = str(uri)
            is_internal = is_uri and uri in related_uris
            formatted.append({
                "property_uri": str(a if direction == "out" else b),
                "property_label": shorten(a if direction == "out" else b),
                "value": uri_str,
                "value_label": shorten(uri) if is_uri else uri_str,
                "is_literal": not is_uri,
                "is_internal": is_internal,
                "internal_href": base_url + entity_href(uri) if is_internal else "",
            })
        return formatted
