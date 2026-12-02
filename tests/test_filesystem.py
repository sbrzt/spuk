# tests/test_filesystem.py

import pytest
from src.settings import TEMPLATES_DIR, OUTPUT_DIR
from pathlib import Path
from rdflib import URIRef, Graph
from src.html_renderer import HTMLRenderer
from src.rdf_serializer import RDFSerializer


class DummyEntity:
    def __init__(self, uri: URIRef):
        self.uri = uri

    def to_dict(self):
        return {
            "uri": str(self.uri),
            "label": "Entity 1"
        }

@pytest.fixture
def parsed_graph():
    graph = Graph()
    TEST_GRAPH = """
# tests/data/test_graph.ttl

@prefix ex: <http://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix sche: <http://w3id.org/sche/ma/> .

<https://w3id.org/changes/4/aldrovandi/pip/foo/1>
    a ex:Entity ;
    rdfs:label "Entity foo 1" ;
    sche:status "active" .

<https://w3id.org/changes/4/aldrovandi/pip/foo/2>
    a ex:Entity ;
    rdfs:label "Entity foo 2" ;
    sche:status "inactive" .

<https://w3id.org/changes/4/aldrovandi/pip/1>
    a ex:Entity ;
    rdfs:label "Entity pip 1" ;
    sche:status "active" .

<https://w3id.org/changes/4/aldrovandi/bub/foo/gog/1>
    a ex:Entity ;
    rdfs:label "Entity bub gog 1" ;
    sche:status "published" .

<https://w3id.org/changes/4/aldrovandi/pip/01/1>
    a ex:Entity ;
    rdfs:label "Entity pip 01 1" ;
    sche:status "archived" .    
"""
    graph.parse(data=TEST_GRAPH, format="turtle")
    return graph

@pytest.fixture
def dummy_entity():
    return DummyEntity(URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"))


def test_write_shard(tmp_path, parsed_graph):
    """The entities of one shard end up together in one file per format."""
    from src.entity_model import Entity
    from src.filesystem import write_shard
    from src.path_resolver import Plan, set_plan

    pattern = r"(.+)/([^/]+/[^/]+)"
    set_plan(Plan("drop last 2 segment(s)", pattern, pattern, []))

    uris = [URIRef(f"https://w3id.org/changes/4/aldrovandi/pip/foo/{n}") for n in (1, 2)]
    entities = [Entity(uri, parsed_graph) for uri in uris]
    renderer = HTMLRenderer(templates_path=Path(TEMPLATES_DIR), site_root=OUTPUT_DIR)
    write_shard("changes/4/aldrovandi/pip", entities, tmp_path, renderer, RDFSerializer())

    base = tmp_path / "changes/4/aldrovandi/pip"
    for extension in ("ttl", "nt", "xml", "jsonld"):
        assert base.with_suffix(f".{extension}").exists()
    from rdflib.namespace import VOID
    from src.void import dataset_iri, site_root
    ttl = Graph().parse(base.with_suffix(".ttl"), format="turtle")
    document = URIRef(f"{site_root()}changes/4/aldrovandi/pip.ttl")
    assert set(ttl.subjects()) == set(uris) | {document}
    assert ttl.value(document, VOID.inDataset) == dataset_iri()
    nt = Graph().parse(base.with_suffix(".nt"), format="nt")
    assert nt.value(URIRef(f"{site_root()}changes/4/aldrovandi/pip.nt"), VOID.inDataset) == dataset_iri()
    html = base.with_suffix(".html").read_text()
    assert 'id="foo/1"' in html and 'id="foo/2"' in html
    assert "Entity foo 1" in html and "Entity foo 2" in html
    set_plan(Plan())


def test_write_entities_index_chunks_rows(tmp_path, monkeypatch):
    import json
    from src import filesystem

    class Renderer:
        def render_entities(self):
            return "<html></html>"

    monkeypatch.setattr(filesystem, "ENTITIES_CHUNK", 2)
    rows = [[f"http://example.org/{i}", f"{i}/{i}.html", ["http://example.org/A", f"http://example.org/T{i % 2}"], 1, 0, 0, None if i else "zero"] for i in range(5)]
    labels = filesystem.write_entities_index(iter(rows), lambda uri: uri.rsplit("/", 1)[-1], tmp_path, Renderer())
    assert labels == (1, 5)

    index = json.loads((tmp_path / "entities/index.json").read_text())
    assert (index["total"], index["chunk_size"], index["chunks"]) == (5, 2, 3)
    assert index["types"] == ["http://example.org/A", "http://example.org/T0", "http://example.org/T1"]
    assert index["labels"] == ["A", "T0", "T1"]
    assert index["counts"] == [5, 3, 2]
    chunks = [json.loads((tmp_path / f"entities/{n}.json").read_text()) for n in range(3)]
    assert [len(chunk) for chunk in chunks] == [2, 2, 1]
    assert chunks[2][0][:3] == ["http://example.org/4", "4/4.html", [0, 1]]
    assert (tmp_path / "entities.html").exists()


def test_hub_entity_turtle_is_written_without_prefixes(tmp_path, monkeypatch):
    from src import rdf_serializer

    monkeypatch.setattr(rdf_serializer, "TURTLE_PRETTY_LIMIT", 2)
    hub = URIRef("http://example.org/hub")
    subgraph = Graph()
    for i in range(3):
        subgraph.add((URIRef(f"http://example.org/{i}/1"), URIRef("http://example.org/type"), hub))
    RDFSerializer().serialize_entity(hub, subgraph, {"ttl": tmp_path / "hub.ttl"}, subgraph)

    text = (tmp_path / "hub.ttl").read_text()
    assert "@prefix" not in text
    assert set(Graph().parse(data=text, format="turtle")) == set(subgraph)


def test_write_dump_holds_every_triple(tmp_path, parsed_graph):
    from src.disk_store import DiskStore
    from src.filesystem import write_dump

    graph = Graph(store=DiskStore(tmp_path / "index.sqlite"))
    for triple in parsed_graph:
        graph.add(triple)
    write_dump(graph, tmp_path)
    assert set(Graph().parse(tmp_path / "dump.nt", format="nt")) == set(parsed_graph)


def test_write_class_properties(tmp_path):
    import json
    from collections import Counter
    from src.filesystem import write_class_properties

    ex = lambda name: URIRef(f"http://example.org/{name}")
    usage = Counter({(ex("A"), ex("p")): 1, (ex("A"), ex("q")): 2, (ex("B"), ex("p")): 3})
    (tmp_path / "entities").mkdir()
    write_class_properties(usage, Counter({ex("A"): 2, ex("B"): 3}), lambda uri: "ex:" + uri.rsplit("/", 1)[-1], tmp_path)
    data = json.loads((tmp_path / "entities/properties.json").read_text())
    assert data["http://example.org/A"] == {
        "entities": 2,
        "properties": [["http://example.org/q", "ex:q", 2], ["http://example.org/p", "ex:p", 1]],
    }
    assert data["http://example.org/B"]["properties"] == [["http://example.org/p", "ex:p", 3]]


def test_write_dataset_holds_data_and_description(tmp_path, parsed_graph):
    """One TriG file: the data and its description, each in its own named graph."""
    from rdflib import Dataset, Literal
    from rdflib.namespace import DCTERMS
    from src.disk_store import DiskStore
    from src.filesystem import write_dataset
    from src.void import dataset_iri, description_iri

    graph = Graph(store=DiskStore(tmp_path / "index.sqlite"))
    for triple in parsed_graph:
        graph.add(triple)
    description = Graph()
    description.bind("dcterms", DCTERMS)
    description.add((dataset_iri(), DCTERMS.title, Literal("A graph")))
    write_dataset(graph, description, tmp_path / "dataset.trig")

    dataset = Dataset()
    dataset.parse(tmp_path / "dataset.trig", format="trig")
    assert set(dataset.graph(dataset_iri())) == set(parsed_graph)
    assert set(dataset.graph(description_iri())) == set(description)
    assert "dcterms:title" in (tmp_path / "dataset.trig").read_text()


def test_config_change_rebuilds_pages(tmp_path):
    from src.manifest import hash_templates

    config = tmp_path / "config.toml"
    config.write_text("a = 1")
    before = hash_templates(tmp_path, config)
    config.write_text("a = 2")
    assert hash_templates(tmp_path, config) != before
