# tests/test_disk_store.py

import multiprocessing
from rdflib import BNode, Graph, Literal, Namespace, URIRef, RDF, XSD
from rdflib.compare import isomorphic
from src.disk_store import DiskStore
from src.entity_model import Entity, get_entity_uris
from src.graph_loader import load_graph

EX = Namespace("http://example.org/")

TRIPLES = [
    (EX.a, RDF.type, EX.Type),
    (EX.a, EX.label, Literal("plain")),
    (EX.a, EX.label, Literal("ciao \"mondo\"\n\tè", lang="it")),
    (EX.a, EX.size, Literal(42)),
    (EX.a, EX.when, Literal("2024-01-01", datatype=XSD.date)),
    (EX.a, EX.knows, EX.b),
    (EX.b, EX.knows, EX.a),
    (BNode("x"), EX.about, EX.a),
]


def disk_graph(tmp_path):
    graph = Graph(store=DiskStore(tmp_path / "graph.sqlite"))
    for triple in TRIPLES:
        graph.add(triple)
    graph.add(TRIPLES[0])
    graph.commit()
    return graph


def test_disk_graph_behaves_like_a_memory_graph(tmp_path):
    graph = disk_graph(tmp_path)
    memory = Graph()
    for triple in TRIPLES:
        memory.add(triple)

    assert len(graph) == len(TRIPLES)
    assert set(graph) == set(memory)
    assert set(graph.triples((EX.a, None, None))) == set(memory.triples((EX.a, None, None)))
    assert set(graph.triples((None, None, EX.a))) == set(memory.triples((None, None, EX.a)))
    assert set(graph.objects(EX.a, EX.label)) == set(memory.objects(EX.a, EX.label))
    assert (EX.b, None, None) in graph
    assert (EX.missing, None, None) not in graph
    assert get_entity_uris(graph) == [EX.a, EX.b]

    on_disk, in_memory = Entity(EX.a, graph), Entity(EX.a, memory)
    assert isomorphic(on_disk.get_entity_subgraph(), in_memory.get_entity_subgraph())
    assert set(on_disk.get_related_entities()) == set(in_memory.get_related_entities())


def test_load_graph_into_index_keeps_prefixes(tmp_path):
    source = {"type": "file", "file_path": "tests/data/test_graph.ttl", "file_format": "turtle"}
    graph = load_graph(source, tmp_path / "graph.sqlite")
    memory = load_graph(source)
    assert set(graph) == set(memory)
    assert dict(graph.namespaces())["ex"] == dict(memory.namespaces())["ex"]


_graph = None


def _count_in_worker(_):
    return len(_graph), len(list(_graph.triples((EX.a, None, None))))


def test_forked_workers_can_read(tmp_path):
    global _graph
    _graph = disk_graph(tmp_path)
    with multiprocessing.get_context("fork").Pool(2) as pool:
        results = pool.map(_count_in_worker, range(4))
    assert results == [(len(TRIPLES), 6)] * 4
    assert len(_graph) == len(TRIPLES)


def test_formats_with_named_graphs_load_into_one_graph(tmp_path):
    """JSON-LD, TriG and N-Quads parsers need a context-aware store: every named graph ends up in the one graph."""
    sources = {
        "json-ld": '{"@context": {"ex": "http://example.org/"}, "@id": "ex:a", "ex:p": {"@id": "ex:b"},'
                   ' "@graph": [{"@id": "ex:c", "ex:p": {"@id": "ex:d"}}]}',
        "trig": "@prefix ex: <http://example.org/> . ex:a ex:p ex:b . ex:g { ex:c ex:p ex:d . }",
        "nquads": "<http://example.org/a> <http://example.org/p> <http://example.org/b> .\n"
                  "<http://example.org/c> <http://example.org/p> <http://example.org/d> <http://example.org/g> .\n",
    }
    for file_format, text in sources.items():
        path = tmp_path / f"source.{file_format}"
        path.write_text(text, encoding="utf-8")
        graph = load_graph({"type": "file", "file_path": path, "file_format": file_format}, tmp_path / "graph.sqlite")
        assert (EX.c, EX.p, EX.d) in graph, file_format
        assert (EX.a, EX.p, EX.b) in graph or file_format == "json-ld", file_format
