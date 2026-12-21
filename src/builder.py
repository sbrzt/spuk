# src/builder.py

import multiprocessing
import os
import time
from src.settings import (
    BUILT_DUMP,
    CONFIG_PATH,
    DATASET,
    DUMP_PATH,
    GRAPH_SOURCE,
    OUTPUT_DIR,
    TEMPLATES_DIR,
    STATIC_DIR,
    DOCUMENTATION_DIR,
    INDEX_CARDS,
    INDEX_CHARTS,
    ENTITIES_PER_FILE,
    MAX_EXTRA_RULES
)
from collections import Counter, defaultdict
from pathlib import Path
from src.path_resolver import PLAN_FILE, get_plan, get_shard_output_files, plan_shards, set_plan, shard_of, uri_path
from src.purl import htaccess
from src.graph_loader import load_graph
from src.entity_model import Entity, get_entity_uris
from src.html_renderer import HTMLRenderer
from src.rdf_serializer import RDFSerializer
from src.stats_collector import (
    collect_graph_stats, build_index_cards, build_index_charts, class_property_counts, common_uri_space, make_shortener
)
from src.filesystem import (
    write_index_html, write_entities_index, write_class_properties, entity_row, write_shard, write_query_html,
    copy_static, clean_output_dir, write_documentation_html,
    list_doc_files, doc_title, shard_output_files_exist, write_dataset, write_dump, RESERVED_PAGES
)
from src.void import DATASET_FILE, DESCRIPTION_FILE, void_description
from src.manifest import hash_templates, hash_shard, load_manifest, save_manifest
from src.report import build_report, write_report
from tqdm import tqdm


GRAPH_INDEX = Path(".spuk-graph.sqlite")

_worker_builder = None


def _write_shard(index):
    builder = _worker_builder
    shard, uris = builder.shards[index]
    entities = [Entity(uri, builder.graph) for uri in uris]
    new_hash = hash_shard(entities, builder.template_hash)
    unchanged = (
        builder.old_manifest.get(shard) == new_hash
        and shard_output_files_exist(shard, OUTPUT_DIR)
    )
    if not unchanged:
        write_shard(shard, entities, OUTPUT_DIR, builder.renderer, builder.serializer)
    return shard, new_hash, [entity_row(entity) for entity in entities], class_property_counts(entities)


class SiteBuilder:
    def __init__(self):
        self.graph = None
        self.stats = None
        self.index_cards = []
        self.index_charts = []
        self.renderer = None
        self.serializer = None
        self.entities = []
        self.shards = []
        self.template_hash = ""
        self.old_manifest = {}
        self.timings = {}       # seconds per build phase, for the run report
        self.shard_status = {}  # shards rendered, unchanged and removed by the last build
        self._lap_start = time.perf_counter()

    def _lap(self, phase):
        now = time.perf_counter()
        self.timings[phase] = round(now - self._lap_start, 2)
        self._lap_start = now

    def load_data(self):
        self._lap_start = time.perf_counter()
        print("Loading graph...")
        self.graph = load_graph(GRAPH_SOURCE, GRAPH_INDEX, base=DATASET["uri_space"])
        self._lap("load")
        print("Indexing entities...")
        self.entities = get_entity_uris(self.graph)
        self._lap("index")
        local = sum(str(uri).startswith("file:") for uri in self.entities)
        if local:
            print(f"Warning: {local} entity IRI(s) start with file:, as relative IRIs in the source resolve against its path. Set [dataset] uri_space to resolve them against it instead.")
        uri_space = DATASET["uri_space"] or common_uri_space(self.entities)
        print("Computing stats...")
        self.stats = collect_graph_stats(self.graph, uri_space)
        self.index_cards = build_index_cards(self.stats, INDEX_CARDS)
        self.index_charts = build_index_charts(self.graph, self.stats, INDEX_CHARTS)
        if not uri_space:
            print("URI space: unknown, so links to other datasets are not counted. Set [dataset] uri_space.")
        else:
            print(f"URI space: {uri_space} (links to {len({ns for _, ns in self.stats.link_counts})} other namespace(s)).")
            dangling = self.stats.dangling_iris
            if dangling:
                print(f"Warning: {len(dangling)} IRI(s) in the URI space are objects of statements but never described, e.g. {', '.join(dangling[:3])}.")
        self._lap("stats")
        set_plan(plan_shards((uri_path(uri) for uri in self.entities), ENTITIES_PER_FILE, MAX_EXTRA_RULES))
        self.shards = self._group_into_shards()
        self._lap("plan")
        docs_pages = [
            {"title": doc_title(md_file), "href": f"{md_file.stem}.html"}
            for md_file in list_doc_files(DOCUMENTATION_DIR)
        ]
        self.renderer = HTMLRenderer(TEMPLATES_DIR, OUTPUT_DIR, docs_pages)
        self.serializer = RDFSerializer()
        sizes = sorted(len(uris) for _, uris in self.shards)
        print(f"Data loaded: {len(self.graph)} triples, {len(self.entities)} entities.")
        print(
            f"Shards: {len(sizes)} (plan: {get_plan().name}, {len(get_plan().splits)} extra rule(s); "
            f"entities per shard: median {sizes[len(sizes) // 2]}, "
            f"largest {sizes[-1]} in '{max(self.shards, key=lambda shard: len(shard[1]))[0]}')."
        )

    def _group_into_shards(self):
        shards = defaultdict(list)
        seen = {}
        for uri in self.entities:
            place = shard_of(uri)
            if place in seen:
                raise ValueError(f"Output path collision: {seen[place]} and {uri} both map to {place}")
            if place[0] in RESERVED_PAGES:
                raise ValueError(f"Shard '{place[0]}' of {uri} clashes with a core page.")
            if os.sep != "/" and os.sep in place[0]:  # Windows: "\\" would leave the output directory
                raise ValueError(f"Shard '{place[0]}' of {uri} contains '{os.sep}', a path separator on this system.")
            seen[place] = uri
            shards[place[0]].append(uri)
        return sorted(shards.items())

    def _entity_rows(self):
        """Write every shard in parallel, yielding the entities index row of each entity."""
        global _worker_builder
        _worker_builder = self
        self.template_hash = hash_templates(TEMPLATES_DIR, CONFIG_PATH)
        self.old_manifest = load_manifest(OUTPUT_DIR)
        new_manifest = {}
        skipped = 0
        context = multiprocessing.get_context("fork")
        with context.Pool() as pool:
            results = pool.imap(_write_shard, range(len(self.shards)), chunksize=20)
            for shard, new_hash, rows, usage in tqdm(results, total=len(self.shards), desc="Shards", unit="shard"):
                new_manifest[shard] = new_hash
                self.stats.class_properties.update(usage)
                if self.old_manifest.get(shard) == new_hash:
                    skipped += 1
                yield from rows
        orphaned = set(self.old_manifest) - set(new_manifest)
        for shard in orphaned:
            for path in get_shard_output_files(shard, OUTPUT_DIR).values():
                path.unlink(missing_ok=True)
        save_manifest(OUTPUT_DIR, new_manifest)
        self.shard_status = {"rendered": len(new_manifest) - skipped, "unchanged": skipped, "removed": len(orphaned)}
        print(f"Shards: {len(new_manifest) - skipped} rendered, {skipped} unchanged, {len(orphaned)} removed.")

    def _entity_rows_limited(self, limit):
        written = 0
        for shard, uris in tqdm(self.shards, desc="Shards", unit="shard"):
            if written >= limit:
                break
            entities = [Entity(uri, self.graph) for uri in uris]
            write_shard(shard, entities, OUTPUT_DIR, self.renderer, self.serializer)
            self.stats.class_properties.update(class_property_counts(entities))
            written += len(entities)
            yield from map(entity_row, entities)

    def build_static(self):
        print("Updating static files...")
        copy_static(STATIC_DIR, OUTPUT_DIR)

    def build_content(self, limit=None):
        self._lap_start = time.perf_counter()
        print("Rendering content...")
        if not OUTPUT_DIR.exists():
            clean_output_dir(OUTPUT_DIR)
        write_query_html(OUTPUT_DIR, self.renderer)
        (OUTPUT_DIR / "w3id.htaccess").write_text(htaccess(self.stats.uri_space), encoding="utf-8")
        (OUTPUT_DIR / PLAN_FILE).write_text(get_plan().to_json(), encoding="utf-8")
        if DUMP_PATH == BUILT_DUMP:
            write_dump(self.graph, OUTPUT_DIR)  # the data alone, before the description gives its size
        write_documentation_html(DOCUMENTATION_DIR, OUTPUT_DIR, self.renderer)
        self._lap("pages_and_dump")
        self.stats.class_properties = Counter()
        rows = self._entity_rows_limited(limit) if limit else self._entity_rows()
        shorten = make_shortener(self.graph)
        self.stats.labels = write_entities_index(rows, shorten, OUTPUT_DIR, self.renderer)
        self._lap("shards")
        # After the shards, which count the properties each class uses and the entities with a name.
        write_class_properties(self.stats.class_properties, self.stats.class_entity_counts, shorten, OUTPUT_DIR)
        self.index_cards = build_index_cards(self.stats, INDEX_CARDS)
        write_index_html(OUTPUT_DIR, self.renderer, self.index_cards, self.index_charts)
        description = void_description(self.stats, len(self.shards))
        description.serialize(OUTPUT_DIR / DESCRIPTION_FILE, format="turtle", encoding="utf-8")
        write_dataset(self.graph, description, OUTPUT_DIR / DATASET_FILE)
        if not limit:
            copy_static(STATIC_DIR, OUTPUT_DIR)
        self._lap("overview_and_dataset")

    def run_full_build(self):
        started = time.perf_counter()
        self.load_data()
        self.build_content()
        report = build_report(self, time.perf_counter() - started, GRAPH_INDEX)
        print(f"Report: {write_report(report)}")