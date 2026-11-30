# tests/test_stats_collector.py

from rdflib import Graph, URIRef, RDF
import pytest
from src.stats_collector import collect_graph_stats, build_index_cards, build_index_charts


def test_collect_graph_stats():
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
    stats = collect_graph_stats(graph)
    assert stats.total_triples == 15
    assert len(stats.unique_entities) == 5
    assert len(stats.unique_properties) == 3
    assert len(stats.unique_classes) == 1
    expected_models = {
        "http://example.org/",
        "http://www.w3.org/2000/01/rdf-schema#",
        "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "http://w3id.org/sche/ma/",
    }
    assert stats.unique_vocabularies == expected_models
    prop_freqs = dict(stats.top_properties)
    assert prop_freqs == {"rdfs:label": 5, "sche:status": 5}
    assert dict(stats.top_classes) == {"ex:Entity": 5}
    assert {ns for ns, _ in stats.top_vocabularies} == {"ex:", "rdfs:", "rdf:", "sche:"}
    assert all(uri.startswith("https://") for uri, _ in stats.top_entities)

    cards = build_index_cards(stats, ["triples", "classes"])
    assert cards == [{"label": "Triples", "value": 15}, {"label": "Classes", "value": 1}]
    with pytest.raises(ValueError):
        build_index_cards(stats, ["nope"])

    charts = build_index_charts(graph, stats, [
        {"stat": "top_classes", "title": "Top class: {top}"},
        {"stat": "count_by_object", "predicate": "http://w3id.org/sche/ma/status", "type": "line"},
        {"stat": "count_by_object", "predicate": "http://example.org/unused"},
    ])
    assert charts[0] == {"stat": "top_classes", "title": "Top class: ex:Entity", "type": "bar", "data": [("ex:Entity", 5)]}
    assert charts[1]["type"] == "line"
    assert dict(charts[1]["data"]) == {"active": 2, "inactive": 1, "published": 1, "archived": 1}
    assert len(charts) == 2
    with pytest.raises(ValueError):
        build_index_charts(graph, stats, [{"stat": "nope"}])


def test_make_shortener_prefixed_and_unprefixed():
    from rdflib import Graph
    from src.stats_collector import make_shortener
    g = Graph()
    g.bind("aat", "http://vocab.getty.edu/aat/")
    g.bind("crmdig", "http://www.ics.forth.gr/isl/CRMdig/")
    shorten = make_shortener(g)
    assert shorten("http://vocab.getty.edu/aat/300386427") == "aat:300386427"
    assert shorten("http://www.ics.forth.gr/isl/CRMdig/L23_used_software_or_firmware") == "crmdig:L23_used_software_or_firmware"
    assert shorten("http://nowhere.example/item/1") == "http://nowhere.example/item/1"


def test_format_label():
    import pytest
    from src.stats_collector import format_label
    assert format_label("crm:", {}) == "crm:"
    assert format_label("crm:", {"label_strip": ":", "label_case": "upper"}) == "CRM"
    with pytest.raises(ValueError):
        format_label("crm:", {"label_case": "shout"})


def stats_graph():
    graph = Graph()
    graph.parse(format="turtle", data="""
        @prefix ex: <http://example.org/> .
        ex:a a ex:Thing ; ex:knows ex:b, <http://elsewhere.example/x> .
        ex:b a ex:Thing, ex:Other .
        [] a ex:Thing ; ex:knows ex:a .
    """)
    return graph


def test_extract_namespace():
    from src.stats_collector import extract_namespace
    for uri, namespace in (
        ("http://vocab.getty.edu/aat/300386427", "http://vocab.getty.edu/aat/"),
        ("http://www.w3.org/2000/01/rdf-schema#label", "http://www.w3.org/2000/01/rdf-schema#"),
        ("https://sws.geonames.org/3181928/", "https://sws.geonames.org/"),
        ("urn:isbn:123", "urn"),
    ):
        assert extract_namespace(URIRef(uri)) == namespace


def test_controlled_vocabularies(monkeypatch):
    from rdflib.namespace import VOID
    from src import stats_collector, void

    graph = Graph()
    graph.parse(format="turtle", data="""
        @prefix ex: <http://example.org/> .
        @prefix aat: <http://vocab.getty.edu/aat/> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        ex:a a ex:Thing ; ex:kind aat:300, <http://example.org/terms/t> ; ex:uses aat:301 .
        ex:b ex:kind aat:300, "a string" ; ex:other <http://elsewhere.example/x> .
        <http://example.org/terms/t> rdfs:label "a term described in the graph" .
    """)
    monkeypatch.setattr(stats_collector, "CONTROLLED_PROPERTIES", {
        URIRef("http://example.org/kind"), URIRef("http://example.org/uses"),
    })
    stats = collect_graph_stats(graph)
    assert stats.schema_vocabularies == {
        "http://example.org/",
        "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "http://www.w3.org/2000/01/rdf-schema#",
    }
    assert stats.unique_vocabularies == stats.schema_vocabularies | {
        "http://vocab.getty.edu/aat/", "http://example.org/terms/",
    }
    assert dict(stats.top_vocabularies)["aat:"] == 3
    assert build_index_cards(stats, ["vocabularies"])[0]["value"] == 5

    monkeypatch.setattr(void, "SITE_URL", "https://example.org/kg")
    description = void.void_description(stats)
    dataset = URIRef("https://example.org/kg/void.ttl#dataset")
    assert set(description.objects(dataset, VOID.vocabulary)) == {
        URIRef("http://example.org/"),
        URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns"),
        URIRef("http://www.w3.org/2000/01/rdf-schema"),
    }
    # One linkset per property; a term described in the graph is not a link out of it.
    linksets = {
        (description.value(linkset, VOID.linkPredicate),
         str(description.value(description.value(linkset, VOID.objectsTarget), VOID.uriSpace)),
         description.value(linkset, VOID.triples).toPython())
        for linkset in description.objects(dataset, VOID.subset)
    }
    assert linksets == {
        (URIRef("http://example.org/kind"), "http://vocab.getty.edu/aat/", 2),
        (URIRef("http://example.org/uses"), "http://vocab.getty.edu/aat/", 1),
    }


def test_entities_are_the_iris_that_have_a_page():
    from src.entity_model import get_entity_uris
    graph = stats_graph()
    assert collect_graph_stats(graph).unique_entities == set(get_entity_uris(graph))


def test_void_description(monkeypatch):
    from rdflib import Literal
    from datetime import date
    from rdflib.namespace import DC, DCTERMS, OWL, VOID, XSD
    from src import void

    monkeypatch.setattr(void, "SITE_URL", "https://example.org/kg")
    monkeypatch.setattr(void, "DUMP_PATH", "data/my graph.nt")
    monkeypatch.setattr(void, "DATASET", {
        "title": "A graph", "description": "", "license": "", "version": "1.0", "date": date(2026, 12, 4),
        "creators": ["Ada", "https://orcid.org/0000-0000-0000-0000"],
    })
    graph = void.void_description(collect_graph_stats(stats_graph()))
    dataset = URIRef("https://example.org/kg/void.ttl#dataset")
    one = lambda predicate: graph.value(dataset, predicate, any=False)

    assert one(DCTERMS.title) == Literal("A graph")
    assert one(DCTERMS.license) is None and one(DCTERMS.description) is None
    assert one(OWL.versionInfo) == Literal("1.0")
    assert one(DCTERMS.issued) == Literal("2026-12-04", datatype=XSD.date)
    assert one(DC.creator) == Literal("Ada")
    assert one(DCTERMS.creator) == URIRef("https://orcid.org/0000-0000-0000-0000")
    assert one(VOID.dataDump) == URIRef("https://example.org/kg/data/my%20graph.nt")
    assert [one(p).toPython() for p in (VOID.triples, VOID.entities, VOID.classes, VOID.properties)] == [7, 2, 2, 2]
    classes = {graph.value(p, VOID["class"]): graph.value(p, VOID.entities).toPython()
               for p in graph.objects(dataset, VOID.classPartition)}
    # The blank node is not an entity, so it does not count.
    assert classes == {URIRef("http://example.org/Thing"): 2, URIRef("http://example.org/Other"): 1}
    properties = {graph.value(p, VOID.property): graph.value(p, VOID.triples).toPython()
                  for p in graph.objects(dataset, VOID.propertyPartition)}
    assert properties == {RDF.type: 4, URIRef("http://example.org/knows"): 3}
    assert graph.serialize(format="turtle") == void.void_description(collect_graph_stats(stats_graph())).serialize(format="turtle")
