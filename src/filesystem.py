# src/filesystem.py

import os
import json
import shutil
from pathlib import Path
from rdflib import Dataset, URIRef, Graph
from rdflib.namespace import DCTERMS, VOID
from itertools import islice
from typing import Iterable, List, Tuple
from urllib.parse import quote
from src.path_resolver import get_shard_output_files
from src.html_renderer import HTMLRenderer
from src.rdf_serializer import RDFSerializer
from src.entity_model import Entity
from src.settings import BUILT_DUMP, DATASET, GRAPH_SOURCE
from src.void import dataset_iri, description_iri, site_root


def clean_output_dir(output_dir: Path) -> None:
    if output_dir.exists():
        for item in output_dir.iterdir():
            if item.is_file() or item.is_symlink():
                item.unlink()
            elif item.is_dir():
                shutil.rmtree(item)
    else:
        output_dir.mkdir(parents=True, exist_ok=True)


def shard_output_files_exist(shard: str, output_dir: Path) -> bool:
    return all(path.exists() for path in get_shard_output_files(shard, output_dir).values())


def write_html_file(content: str, output_path: Path) -> None:
    output_path.write_text(content, encoding="utf-8")


def write_index_html(output_dir: Path, renderer: HTMLRenderer, cards, charts, quality=()) -> None:
    html_content = renderer.render_index(cards, charts, quality)
    output_path = output_dir / "index.html"
    write_html_file(html_content, output_path)


def write_query_html(output_dir: Path, renderer: HTMLRenderer) -> None:
    html_content = renderer.render_query()
    output_path = output_dir / "query.html"
    write_html_file(html_content, output_path)


ENTITIES_CHUNK = 10_000


def entity_row(entity: Entity) -> list:
    return [
        str(entity.uri),
        entity.href,
        entity.types,
        entity.subject_triple_count,
        entity.object_triple_count,
        entity.related_entity_count,
        entity.label,
    ]


def write_entities_index(rows: Iterable[list], shorten, output_dir: Path, renderer: HTMLRenderer) -> Tuple[int, int]:
    """Returns (entities with a display name, entities)."""
    write_html_file(renderer.render_entities(), output_dir / "entities.html")
    index_dir = output_dir / "entities"
    index_dir.mkdir(parents=True, exist_ok=True)
    dump = lambda data, name: (index_dir / name).write_text(
        json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
    )
    type_ids = {}
    counts = []
    total = chunks = labelled = 0
    rows = iter(rows)
    while chunk := list(islice(rows, ENTITIES_CHUNK)):
        for row in chunk:
            labelled += row[6] is not None
            row[2] = [type_ids.setdefault(t, len(type_ids)) for t in row[2]]
            counts += [0] * (len(type_ids) - len(counts))
            for i in row[2]:
                counts[i] += 1
        dump(chunk, f"{chunks}.json")
        total += len(chunk)
        chunks += 1
    dump({
        "total": total,
        "chunk_size": ENTITIES_CHUNK,
        "chunks": chunks,
        "types": list(type_ids),
        "labels": [shorten(t) for t in type_ids],
        "counts": counts,
    }, "index.json")
    return labelled, total


def write_class_properties(class_properties, class_entity_counts, shorten, output_dir: Path) -> None:
    """entities/properties.json: for each class, how many of its entities use each property."""
    used = {}
    for (cls, prop), n in sorted(class_properties.items(), key=lambda item: (-item[1], item[0])):
        used.setdefault(str(cls), {"entities": class_entity_counts[cls], "properties": []})
        used[str(cls)]["properties"].append([str(prop), shorten(prop), n])
    (output_dir / "entities" / "properties.json").write_text(
        json.dumps(used, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
    )


def write_shard(shard: str, entities: List[Entity], output_dir: Path, renderer: HTMLRenderer, serializer: RDFSerializer) -> None:
    """One HTML page and one file per RDF format, holding every entity of the shard."""
    paths = get_shard_output_files(shard, output_dir)
    paths["html"].parent.mkdir(parents=True, exist_ok=True)
    write_html_file(renderer.render_shard(shard, entities), paths.pop("html"))
    subgraph = Graph(bind_namespaces="none")
    for prefix, namespace in (*entities[0].graph.namespaces(), ("void", VOID), ("dcterms", DCTERMS)):
        subgraph.bind(prefix, namespace, override=False)
    for entity in entities:
        for triple in entity.subject_triples + entity.object_triples:
            subgraph.add(triple)
    # Each RDF document states its license and the dataset it belongs to.
    for extension, path in paths.items():
        document = URIRef(f"{site_root()}{quote(shard)}.{extension}")
        about = [(document, VOID.inDataset, dataset_iri())]
        if DATASET["license"]:
            about.append((document, DCTERMS.license, URIRef(DATASET["license"])))
        for triple in about:
            subgraph.add(triple)
        serializer.serialize_entity(None, None, {extension: path}, subgraph)
        for triple in about:
            subgraph.remove(triple)


def write_dump(graph: Graph, output_dir: Path) -> None:
    graph.serialize(destination=output_dir / BUILT_DUMP, format="nt", encoding="utf-8")


def write_dataset(graph: Graph, description: Graph, path: Path) -> None:
    """
    One TriG file with the description and the data, each in its own named
    graph. The data is written as N-Triples lines, valid TriG that streams
    instead of building the whole pretty-printed file in memory.
    """
    head = Dataset()
    for prefix, namespace in description.namespaces():
        head.bind(prefix, namespace)
    described = head.graph(description_iri())
    for triple in description:
        described.add(triple)
    with open(path, "wb") as stream:
        stream.write(head.serialize(format="trig", encoding="utf-8"))
        stream.write(f"\n<{dataset_iri()}> {{\n".encode("utf-8"))
        graph.serialize(destination=stream, format="nt", encoding="utf-8")
        stream.write(b"}\n")


RESERVED_PAGES = {"index", "query", "entities", "void", "dump"}


def doc_title(md_file: Path) -> str:
    return md_file.stem.replace("_", " ").capitalize()


def list_doc_files(markdown_dir: Path) -> List[Path]:
    if not markdown_dir.exists():
        return []
    files = []
    for md_file in sorted(markdown_dir.glob("*.md")):
        if md_file.stem in RESERVED_PAGES:
            print(f"Skipping doc '{md_file.name}': name clashes with a core page.")
            continue
        files.append(md_file)
    return files


def write_documentation_html(markdown_dir: Path, output_dir: Path, renderer: HTMLRenderer) -> None:
    for md_file in list_doc_files(markdown_dir):
        html_output_path = output_dir / f"{md_file.stem}.html"
        markdown_text = md_file.read_text(encoding="utf-8")
        content = renderer.render_documentation_page(title=doc_title(md_file), markdown_text=markdown_text)
        write_html_file(content, html_output_path)


def _copy_file_if_changed(src_path: str, dst_path: str) -> bool:
    if os.path.exists(dst_path):
        src_stat = os.stat(src_path)
        dst_stat = os.stat(dst_path)
        if src_stat.st_size == dst_stat.st_size and src_stat.st_mtime <= dst_stat.st_mtime:
            return False
    shutil.copy2(src_path, dst_path)
    return True


def copy_static(src_dir, dst_dir):
    os.makedirs(dst_dir, exist_ok=True)
    copied = 0
    total = 0
    for item in os.listdir(src_dir):
        if item == "data" and GRAPH_SOURCE.get("type") != "file":
            continue
        src_path = os.path.join(src_dir, item)
        dst_path = os.path.join(dst_dir, item)
        if os.path.isdir(src_path):
            os.makedirs(dst_path, exist_ok=True)
            for root, _dirs, files in os.walk(src_path):
                rel = os.path.relpath(root, src_path)
                dst_root = os.path.join(dst_path, rel) if rel != "." else dst_path
                os.makedirs(dst_root, exist_ok=True)
                for name in files:
                    total += 1
                    if _copy_file_if_changed(os.path.join(root, name), os.path.join(dst_root, name)):
                        copied += 1
        else:
            total += 1
            if _copy_file_if_changed(src_path, dst_path):
                copied += 1
    print(f"Static files: {copied} copied, {total - copied} unchanged.")