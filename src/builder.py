# src/builder.py

import multiprocessing
import shutil
from src.settings import (
    GRAPH_SOURCE,
    OUTPUT_DIR,
    TEMPLATES_DIR,
    STATIC_DIR,
    DOCUMENTATION_DIR,
    INDEX_CARDS,
    INDEX_CHARTS
)
from pathlib import Path
from rdflib import URIRef
from src.path_resolver import get_entity_output_files
from src.graph_loader import load_graph
from src.entity_model import Entity, get_entity_uris
from src.html_renderer import HTMLRenderer
from src.rdf_serializer import RDFSerializer
from src.stats_collector import collect_graph_stats, build_index_cards, build_index_charts, make_shortener
from src.filesystem import (
    ensure_entity_folder_exists, write_index_html, write_entities_index, entity_row,
    write_entity_html, write_entity_rdf, write_query_html,
    copy_static, clean_output_dir, write_documentation_html,
    list_doc_files, doc_title, entity_output_files_exist
)
from src.manifest import hash_templates, hash_entity, load_manifest, save_manifest
from tqdm import tqdm


GRAPH_INDEX = Path(".spuk-graph.sqlite")

_worker_builder = None


def _write_entity(index):
    builder = _worker_builder
    entity = Entity(builder.entities[index], builder.graph)
    new_hash = hash_entity(entity, builder.template_hash)
    uri = str(entity.uri)
    unchanged = (
        builder.old_manifest.get(uri) == new_hash
        and entity_output_files_exist(entity.uri, OUTPUT_DIR)
    )
    if not unchanged:
        builder._write_entity(entity)
    return uri, new_hash, entity_row(entity)


class SiteBuilder:
    def __init__(self):
        self.graph = None
        self.stats = None
        self.index_cards = []
        self.index_charts = []
        self.renderer = None
        self.serializer = None
        self.entities = []
        self.template_hash = ""
        self.old_manifest = {}

    def load_data(self):
        print("Loading graph...")
        self.graph = load_graph(GRAPH_SOURCE, GRAPH_INDEX)
        print("Computing stats...")
        self.stats = collect_graph_stats(self.graph)
        self.index_cards = build_index_cards(self.stats, INDEX_CARDS)
        self.index_charts = build_index_charts(self.graph, self.stats, INDEX_CHARTS)
        print("Indexing entities...")
        self.entities = get_entity_uris(self.graph)
        self._check_path_collisions()
        docs_pages = [
            {"title": doc_title(md_file), "href": f"{md_file.stem}.html"}
            for md_file in list_doc_files(DOCUMENTATION_DIR)
        ]
        self.renderer = HTMLRenderer(TEMPLATES_DIR, OUTPUT_DIR, docs_pages)
        self.serializer = RDFSerializer()
        print(f"Data loaded: {len(self.graph)} triples, {len(self.entities)} entities.")

    def _check_path_collisions(self):
        seen = {}
        for uri in self.entities:
            path = get_entity_output_files(uri, OUTPUT_DIR)["dir"]
            if path in seen:
                raise ValueError(f"Output path collision: {seen[path]} and {uri} both map to {path}")
            seen[path] = uri

    def _write_entity(self, entity):
        ensure_entity_folder_exists(entity.uri, OUTPUT_DIR)
        write_entity_html(entity, OUTPUT_DIR, self.renderer)
        write_entity_rdf(entity.uri, OUTPUT_DIR, self.graph, self.serializer, entity.get_entity_subgraph())

    def _entity_rows(self):
        global _worker_builder
        _worker_builder = self
        self.template_hash = hash_templates(TEMPLATES_DIR)
        self.old_manifest = load_manifest(OUTPUT_DIR)
        new_manifest = {}
        skipped = 0
        context = multiprocessing.get_context("fork")
        with context.Pool() as pool:
            results = pool.imap(_write_entity, range(len(self.entities)), chunksize=200)
            for uri, new_hash, row in tqdm(results, total=len(self.entities), desc="Entities", unit="entity"):
                new_manifest[uri] = new_hash
                if self.old_manifest.get(uri) == new_hash:
                    skipped += 1
                yield row
        orphaned = set(self.old_manifest) - set(new_manifest)
        for uri in orphaned:
            entity_dir = get_entity_output_files(URIRef(uri), OUTPUT_DIR)["dir"]
            if entity_dir.exists():
                shutil.rmtree(entity_dir)
        save_manifest(OUTPUT_DIR, new_manifest)
        print(f"Entities: {len(new_manifest) - skipped} rendered, {skipped} unchanged, {len(orphaned)} removed.")

    def _entity_rows_limited(self, limit):
        for uri in tqdm(self.entities[:limit], desc="Entities", unit="entity"):
            entity = Entity(uri, self.graph)
            self._write_entity(entity)
            yield entity_row(entity)

    def build_static(self):
        print("Updating static files...")
        copy_static(STATIC_DIR, OUTPUT_DIR)

    def build_content(self, limit=None):
        print("Rendering content...")
        if not OUTPUT_DIR.exists():
            clean_output_dir(OUTPUT_DIR)
        write_index_html(OUTPUT_DIR, self.renderer, self.index_cards, self.index_charts)
        write_query_html(OUTPUT_DIR, self.renderer)
        write_documentation_html(DOCUMENTATION_DIR, OUTPUT_DIR, self.renderer)
        rows = self._entity_rows_limited(limit) if limit else self._entity_rows()
        write_entities_index(rows, make_shortener(self.graph), OUTPUT_DIR, self.renderer)
        if not limit:
            copy_static(STATIC_DIR, OUTPUT_DIR)

    def run_full_build(self):
        self.load_data()
        self.build_content()