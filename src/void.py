# src/void.py
#
# The machine-readable description of the published dataset (VoID).

from rdflib import Graph, Literal, URIRef, RDF
from rdflib.namespace import DC, DCTERMS, FOAF, OWL, VOID
from urllib.parse import quote
from src.settings import DATASET, DUMP_PATH, GRAPH_SOURCE, SITE_URL
from src.stats_collector import GraphStats

VOID_FILE = "void.ttl"
FORMATS = ("Turtle", "N-Triples", "RDF_XML", "JSON-LD")


def _is_iri(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def void_description(stats: GraphStats) -> Graph:
    site = SITE_URL.rstrip("/") + "/"
    dataset = URIRef(f"{site}{VOID_FILE}#dataset")
    graph = Graph(bind_namespaces="none")
    for prefix, namespace in (("void", VOID), ("dcterms", DCTERMS), ("dc", DC), ("foaf", FOAF), ("owl", OWL)):
        graph.bind(prefix, namespace)

    def add(predicate, value):
        graph.add((dataset, predicate, value))

    add(RDF.type, VOID.Dataset)
    add(FOAF.homepage, URIRef(site))
    add(VOID.dataDump, URIRef(site + quote(DUMP_PATH)))
    if GRAPH_SOURCE["type"] == "sparql":
        add(VOID.sparqlEndpoint, URIRef(GRAPH_SOURCE["sparql_endpoint"]))
    for name in FORMATS:
        add(VOID.feature, URIRef(f"http://www.w3.org/ns/formats/{name}"))
    if DATASET["title"]:
        add(DCTERMS.title, Literal(DATASET["title"]))
    if DATASET["description"]:
        add(DCTERMS.description, Literal(DATASET["description"]))
    if DATASET["version"]:
        add(OWL.versionInfo, Literal(DATASET["version"]))
    if DATASET["date"]:
        add(DCTERMS.issued, Literal(DATASET["date"]))
    if DATASET["license"]:
        add(DCTERMS.license, URIRef(DATASET["license"]))
    for creator in DATASET["creators"]:
        # dcterms:creator takes a resource; a plain name needs dc:creator.
        if _is_iri(creator):
            add(DCTERMS.creator, URIRef(creator))
        else:
            add(DC.creator, Literal(creator))

    add(VOID.triples, Literal(stats.total_triples))
    add(VOID.entities, Literal(len(stats.unique_entities)))
    add(VOID.properties, Literal(len(stats.unique_properties)))
    add(VOID.classes, Literal(sum(isinstance(c, URIRef) for c in stats.unique_classes)))
    for namespace in stats.schema_vocabularies:
        if _is_iri(namespace):
            # VoID wants the IRI of the vocabulary without the final hash.
            add(VOID.vocabulary, URIRef(namespace.removesuffix("#")))
    # Partitions get IRIs, not blank nodes, so that every build writes the same file.
    for i, (cls, count) in enumerate(sorted(stats.class_entity_counts.items()), 1):
        partition = URIRef(f"{site}{VOID_FILE}#class-{i}")
        add(VOID.classPartition, partition)
        graph.add((partition, VOID["class"], cls))
        graph.add((partition, VOID.entities, Literal(count)))
    for i, (prop, count) in enumerate(sorted(stats.property_counts.items()), 1):
        partition = URIRef(f"{site}{VOID_FILE}#property-{i}")
        add(VOID.propertyPartition, partition)
        graph.add((partition, VOID.property, prop))
        graph.add((partition, VOID.triples, Literal(count)))
    # Controlled vocabularies are not void:vocabulary, which is for the ones that
    # define properties and classes. A linkset has one property and one target.
    links = {key: n for key, n in stats.linkset_counts.items() if _is_iri(key[1])}
    targets = {}
    for i, namespace in enumerate(sorted({namespace for _, namespace in links}), 1):
        targets[namespace] = URIRef(f"{site}{VOID_FILE}#controlled-vocabulary-{i}")
        graph.add((targets[namespace], RDF.type, VOID.Dataset))
        graph.add((targets[namespace], VOID.uriSpace, Literal(namespace)))
    for i, ((prop, namespace), count) in enumerate(sorted(links.items()), 1):
        linkset = URIRef(f"{site}{VOID_FILE}#linkset-{i}")
        add(VOID.subset, linkset)
        graph.add((linkset, RDF.type, VOID.Linkset))
        graph.add((linkset, VOID.subjectsTarget, dataset))
        graph.add((linkset, VOID.objectsTarget, targets[namespace]))
        graph.add((linkset, VOID.linkPredicate, prop))
        graph.add((linkset, VOID.triples, Literal(count)))
    return graph
