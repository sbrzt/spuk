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
        {"stat": "count_by_object", "predicate": "http://w3id.org/sche/ma/status"},
        {"stat": "count_by_object", "predicate": "http://example.org/unused"},
    ])
    assert charts[0] == {"stat": "top_classes", "title": "Top class: ex:Entity", "data": [("ex:Entity", 5)]}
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
    from collections import Counter
    from decimal import Decimal
    from rdflib.namespace import DC, DCAT, DCTERMS, FOAF, OWL, SKOS, VOID, XSD
    from src import void

    monkeypatch.setattr(void, "SITE_URL", "https://example.org/kg")
    monkeypatch.setattr(void, "DATASET", {
        "title": "A graph", "description": "", "license": "", "version": "1.0", "date": date(2026, 12, 4),
        "creators": ["Ada", "https://orcid.org/0000-0000-0000-0000"], "modified": date(2026, 12, 5),
        "publisher": "Some Lab", "sources": ["https://example.org/source"],
        "subjects": ["http://www.wikidata.org/entity/Q735", "manuscripts"], "keywords": ["art"],
        "identifier": "10.5281/zenodo.1", "contact_name": "Help desk", "contact_email": "help@example.org",
        "contact_url": "", "spatial": ["https://sws.geonames.org/3181928/", "Bologna"],
        "temporal_start": 1522, "temporal_end": date(1605, 5, 4), "conforms_to": ["http://www.cidoc-crm.org/cidoc-crm/"],
    })
    stats = lambda: collect_graph_stats(stats_graph(), "http://example.org/")
    monkeypatch.setattr(void, "LABEL_PATH", ["http://example.org/name"])
    monkeypatch.setattr(void, "DUMP_PATH", "data/my graph.nt")
    usage = Counter({(URIRef("http://example.org/Thing"), URIRef("http://example.org/knows")): 1})

    def describe():
        described = stats()
        described.class_properties, described.labels = usage, (1, 4)
        return void.void_description(described, documents=4)

    graph = describe()
    dataset = URIRef("https://example.org/kg/void.ttl#dataset")
    one = lambda predicate: graph.value(dataset, predicate, any=False)

    assert one(DCTERMS.title) == Literal("A graph")
    assert one(DCTERMS.license) is None and one(DCTERMS.description) is None
    assert one(OWL.versionInfo) == Literal("1.0")
    assert one(DCTERMS.issued) == Literal("2026-12-04", datatype=XSD.date)
    assert one(DC.creator) == Literal("Ada")
    assert one(DCTERMS.creator) == URIRef("https://orcid.org/0000-0000-0000-0000")
    assert set(graph.objects(dataset, VOID.dataDump)) == {
        URIRef("https://example.org/kg/data/my%20graph.nt"), URIRef("https://example.org/kg/dataset.trig"),
    }
    assert [one(p).toPython() for p in (VOID.triples, VOID.entities, VOID.classes, VOID.properties)] == [7, 2, 2, 2]
    classes = {graph.value(p, VOID["class"]): graph.value(p, VOID.entities).toPython()
               for p in graph.objects(dataset, VOID.classPartition)}
    # The blank node is not an entity, so it does not count.
    assert classes == {URIRef("http://example.org/Thing"): 2, URIRef("http://example.org/Other"): 1}
    properties = {graph.value(p, VOID.property): graph.value(p, VOID.triples).toPython()
                  for p in graph.objects(dataset, VOID.propertyPartition)}
    assert properties == {RDF.type: 4, URIRef("http://example.org/knows"): 3}
    assert graph.serialize(format="turtle") == describe().serialize(format="turtle")

    assert one(DCTERMS.modified) == Literal("2026-12-05", datatype=XSD.date)
    assert one(DC.publisher) == Literal("Some Lab") and one(DCTERMS.publisher) is None
    assert one(DCTERMS.source) == URIRef("https://example.org/source")
    assert one(DCTERMS.subject) == URIRef("http://www.wikidata.org/entity/Q735")
    assert one(DC.subject) == Literal("manuscripts")
    assert one(DCAT.keyword) == Literal("art")
    assert one(VOID.uriSpace) == Literal("http://example.org/")
    assert [one(p).toPython() for p in (VOID.distinctSubjects, VOID.distinctObjects, VOID.documents)] == [3, 5, 4]
    assert set(graph.objects(dataset, VOID.exampleResource)) == {URIRef("http://example.org/a"), URIRef("http://example.org/b")}
    media = {graph.value(d, DCAT.downloadURL): graph.value(d, DCAT.mediaType) for d in graph.objects(dataset, DCAT.distribution)}
    iana = "https://www.iana.org/assignments/media-types/"
    assert media == {
        URIRef("https://example.org/kg/data/my%20graph.nt"): URIRef(iana + "application/n-triples"),
        URIRef("https://example.org/kg/dataset.trig"): URIRef(iana + "application/trig"),
    }
    assert graph.value(URIRef("https://example.org/kg/void.ttl"), FOAF.primaryTopic) == dataset
    # Inside the class partition of ex:Thing, ex:knows is used by 1 of its 2 entities.
    thing = next(p for p in graph.objects(dataset, VOID.classPartition) if graph.value(p, VOID["class"]) == URIRef("http://example.org/Thing"))
    [used] = graph.objects(thing, VOID.propertyPartition)
    assert (graph.value(used, VOID.property), graph.value(used, VOID.distinctSubjects).toPython()) == (URIRef("http://example.org/knows"), 1)
    measurements = {
        graph.value(graph.value(m, void.DQV.isMeasurementOf), void.DQV.inDimension): graph.value(m, void.DQV.value).toPython()
        for m in graph.objects(dataset, void.DQV.hasQualityMeasurement)
    }
    assert measurements == {void.LDQD.understandability: Decimal("0.25"), void.LDQD.completeness: 0}

    assert one(DCTERMS.identifier) == Literal("10.5281/zenodo.1")
    contact = one(DCAT.contactPoint)
    assert graph.value(contact, void.VCARD.hasEmail) == URIRef("mailto:help@example.org")
    assert graph.value(contact, void.VCARD.fn) == Literal("Help desk") and graph.value(contact, void.VCARD.hasURL) is None
    places = set(graph.objects(dataset, DCTERMS.spatial))
    assert URIRef("https://sws.geonames.org/3181928/") in places
    assert {graph.value(p, SKOS.prefLabel) for p in places} - {None} == {Literal("Bologna")}
    period = one(DCTERMS.temporal)
    assert graph.value(period, DCAT.startDate) == Literal("1522", datatype=XSD.gYear)
    assert graph.value(period, DCAT.endDate) == Literal("1605-05-04", datatype=XSD.date)
    assert one(DCTERMS.conformsTo) == URIRef("http://www.cidoc-crm.org/cidoc-crm/")
    formats = {graph.value(d, DCTERMS["format"]) for d in graph.objects(dataset, DCAT.distribution)}
    eu = "http://publications.europa.eu/resource/authority/file-type/"
    assert formats == {URIRef(eu + "RDF_N_TRIPLES"), URIRef(eu + "RDF_TRIG")}
    # ex:knows points out of the URI space once: a linkset to another dataset.
    [linkset] = graph.objects(dataset, VOID.subset)
    target = graph.value(linkset, VOID.objectsTarget)
    assert graph.value(linkset, VOID.linkPredicate) == URIRef("http://example.org/knows")
    assert graph.value(target, VOID.uriSpace) == Literal("http://elsewhere.example/")
    assert str(target).endswith("#linked-dataset-1")


def test_class_property_counts():
    from src.entity_model import Entity
    from src.stats_collector import class_property_counts
    graph = stats_graph()
    ex = lambda name: URIRef(f"http://example.org/{name}")
    counts = class_property_counts(Entity(ex(n), graph) for n in ("a", "b"))
    # ex:a uses ex:knows twice but counts once; rdf:type is not counted.
    assert counts == {(ex("Thing"), ex("knows")): 1}


def test_entities_are_described_iris_in_the_uri_space():
    graph = Graph()
    graph.parse(format="turtle", data="""
        @prefix ex: <http://example.org/> .
        ex:a ex:knows ex:b .
        ex:b ex:knows <http://other.org/x> .
        <http://other.org/x> ex:name "X" .
        _:n ex:knows ex:a .
    """)
    stats = collect_graph_stats(graph, "http://example.org/")
    assert stats.unique_entities == {URIRef("http://example.org/a"), URIRef("http://example.org/b")}
    assert stats.distinct_subjects == 4
    assert len(collect_graph_stats(graph).unique_entities) == 3


def test_literal_and_link_stats():
    from rdflib.namespace import XSD
    from src.stats_collector import common_uri_space
    graph = Graph()
    graph.parse(format="turtle", data="""
        @prefix ex: <http://example.org/> .
        ex:a a ex:Thing ; ex:name "A", "A"@en, "B"@it ; ex:age 3 ;
            ex:same <http://www.wikidata.org/entity/Q1> ; ex:knows ex:missing .
        _:x ex:name "A" .
        ex:b ex:knows _:x .
    """)
    stats = collect_graph_stats(graph, "http://example.org/")
    assert stats.datatype_counts == {XSD.string: 2, RDF.langString: 2, XSD.integer: 1}
    assert stats.language_counts == {"en": 1, "it": 1}
    assert (stats.distinct_literals, stats.distinct_blank_nodes) == (4, 1)
    assert (stats.distinct_subjects, stats.distinct_objects) == (3, 8)
    # The class is not dangling, ex:missing is; the type and in-space objects are not links.
    assert stats.dangling_iris == [URIRef("http://example.org/missing")]
    assert stats.link_counts == {(URIRef("http://example.org/same"), "http://www.wikidata.org/entity/"): 1}
    assert dict(stats.top_languages) == {"en": 1, "it": 1}
    assert stats.top_linked_datasets == [("http://www.wikidata.org/entity/", 1)]
    stats.labels = (2, 3)
    cards = build_index_cards(stats, ["literals", "languages", "linked_datasets", "label_coverage"])
    assert [card["value"] for card in cards] == [4, 2, 1, "66%"]
    unknown = collect_graph_stats(graph)
    assert build_index_cards(unknown, ["label_coverage"])[0]["value"] == "n/a"
    assert (unknown.link_counts, unknown.dangling_iris) == ({}, [])

    space = lambda *uris: common_uri_space(sorted(URIRef(u) for u in uris))
    assert space("https://w3id.org/k/acr/a/1", "https://w3id.org/k/act/9/x/1") == "https://w3id.org/k/"
    assert space("http://ex.org/doc#a", "http://ex.org/doc#b") == "http://ex.org/doc#"
    assert space("http://ex.org/a") == "http://ex.org/"
    assert space("http://ex.org/a", "https://ex.org/a") == ""
    assert space("urn:isbn:1", "urn:isbn:2") == "" and space() == ""
