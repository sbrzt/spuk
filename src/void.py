# src/void.py
#
# The machine-readable description of the published dataset (VoID, DCAT, DQV).
# It is published alone (DESCRIPTION_FILE, Turtle) and together with the data in
# one TriG file (DATASET_FILE): the description in the graph named after
# DESCRIPTION_FILE, the data in the graph named after the dataset. The dataset
# and the description get their IRIs from DESCRIPTION_FILE, which is small to
# fetch; the data alone is also published, as DUMP_PATH.

from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Optional
from urllib.parse import quote
from rdflib import Graph, Literal, Namespace, URIRef, RDF
from rdflib.namespace import DC, DCAT, DCTERMS, FOAF, OWL, SKOS, VOID, XSD
from src.purl import MIME_TYPES
from src.settings import BUILT_DUMP, DATASET, DUMP_PATH, GRAPH_SOURCE, LABEL_PATH, OUTPUT_DIR, SITE_URL
from src.stats_collector import GraphStats

DATASET_FILE = "dataset.trig"
DESCRIPTION_FILE = "void.ttl"
FORMATS = ("Turtle", "N-Triples", "RDF_XML", "JSON-LD", "TriG")
# Statistics core VoID has no terms for: https://www.ldf.fi/void-ext
VOID_EXT = Namespace("http://ldf.fi/void-ext#")
DQV = Namespace("http://www.w3.org/ns/dqv#")


def _is_iri(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def site_root() -> str:
    return SITE_URL.rstrip("/") + "/"


def dataset_iri() -> URIRef:
    """The dataset, and the name of the graph that holds its data in DATASET_FILE."""
    return URIRef(f"{site_root()}{DESCRIPTION_FILE}#dataset")


def description_iri() -> URIRef:
    """The description of the dataset, and the name of the graph that holds it in DATASET_FILE."""
    return URIRef(f"{site_root()}{DESCRIPTION_FILE}")


def void_description(stats: GraphStats, documents: Optional[int] = None) -> Graph:
    """`documents`: how many shards the entities are published in."""
    site = site_root()
    base = site + DESCRIPTION_FILE
    dataset = dataset_iri()
    graph = Graph(bind_namespaces="none")
    for prefix, namespace in (
        ("void", VOID), ("void-ext", VOID_EXT), ("dcat", DCAT), ("dqv", DQV), ("dcterms", DCTERMS),
        ("dc", DC), ("foaf", FOAF), ("owl", OWL), ("skos", SKOS), ("xsd", XSD),
    ):
        graph.bind(prefix, namespace)

    def add(predicate, value):
        graph.add((dataset, predicate, value))

    def add_term(term, value):
        # dcterms:creator (publisher, source, subject) takes a resource; a plain name needs dc:creator.
        if _is_iri(value):
            add(DCTERMS[term], URIRef(value))
        else:
            add(DC[term], Literal(value))

    graph.add((description_iri(), RDF.type, VOID.DatasetDescription))
    graph.add((description_iri(), FOAF.primaryTopic, dataset))
    add(RDF.type, VOID.Dataset)
    add(RDF.type, DCAT.Dataset)
    add(FOAF.homepage, URIRef(site))
    add(DCAT.landingPage, URIRef(site))
    # Two dumps: the data alone, and the data with this description (TriG). The
    # TriG file holds its own description, so its size cannot be in it.
    local_dump = OUTPUT_DIR / BUILT_DUMP if DUMP_PATH == BUILT_DUMP else Path(GRAPH_SOURCE["file_path"])
    for name, path, mime, local in (
        ("dump", DUMP_PATH, MIME_TYPES.get(PurePosixPath(DUMP_PATH).suffix[1:]), local_dump),
        ("dump-with-description", DATASET_FILE, "application/trig", None),
    ):
        dump = URIRef(site + quote(path))
        add(VOID.dataDump, dump)
        distribution = URIRef(f"{base}#{name}")
        add(DCAT.distribution, distribution)
        graph.add((distribution, RDF.type, DCAT.Distribution))
        graph.add((distribution, DCAT.downloadURL, dump))
        graph.add((distribution, DCAT.accessURL, dump))
        if mime:
            graph.add((distribution, DCAT.mediaType, URIRef(f"https://www.iana.org/assignments/media-types/{mime}")))
        if local and local.is_file():
            graph.add((distribution, DCAT.byteSize, Literal(local.stat().st_size, datatype=XSD.nonNegativeInteger)))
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
    if DATASET["modified"]:
        add(DCTERMS.modified, Literal(DATASET["modified"]))
    if DATASET["license"]:
        add(DCTERMS.license, URIRef(DATASET["license"]))
    for creator in DATASET["creators"]:
        add_term("creator", creator)
    if DATASET["publisher"]:
        add_term("publisher", DATASET["publisher"])
    for source in DATASET["sources"]:
        add_term("source", source)
    for subject in DATASET["subjects"]:
        add_term("subject", subject)
    for keyword in DATASET["keywords"]:
        add(DCAT.keyword, Literal(keyword))
    if stats.uri_space:
        add(VOID.uriSpace, Literal(stats.uri_space))
    for uri in stats.example_resources:
        add(VOID.exampleResource, uri)

    add(VOID.triples, Literal(stats.total_triples))
    add(VOID.entities, Literal(len(stats.unique_entities)))
    add(VOID.properties, Literal(len(stats.unique_properties)))
    add(VOID.classes, Literal(sum(isinstance(c, URIRef) for c in stats.unique_classes)))
    add(VOID.distinctSubjects, Literal(stats.distinct_subjects))
    add(VOID.distinctObjects, Literal(stats.distinct_objects))
    if documents is not None:
        add(VOID.documents, Literal(documents))
    add(VOID_EXT.distinctLiterals, Literal(stats.distinct_literals))
    add(VOID_EXT.distinctBlankNodes, Literal(stats.distinct_blank_nodes))
    for namespace in stats.schema_vocabularies:
        if _is_iri(namespace):
            # VoID wants the IRI of the vocabulary without the final hash.
            add(VOID.vocabulary, URIRef(namespace.removesuffix("#")))
    # Partitions get IRIs, not blank nodes, so that every build writes the same file.
    # Inside a class partition, one property partition per property its entities
    # use: distinctSubjects / entities is how complete that property is.
    used = defaultdict(list)
    for (cls, prop), count in sorted(stats.class_properties.items()):
        used[cls].append((prop, count))
    for i, (cls, count) in enumerate(sorted(stats.class_entity_counts.items()), 1):
        partition = URIRef(f"{base}#class-{i}")
        add(VOID.classPartition, partition)
        graph.add((partition, VOID["class"], cls))
        graph.add((partition, VOID.entities, Literal(count)))
        for j, (prop, users) in enumerate(used[cls], 1):
            sub = URIRef(f"{base}#class-{i}-property-{j}")
            graph.add((partition, VOID.propertyPartition, sub))
            graph.add((sub, VOID.property, prop))
            graph.add((sub, VOID.distinctSubjects, Literal(users)))
    for i, (prop, count) in enumerate(sorted(stats.property_counts.items()), 1):
        partition = URIRef(f"{base}#property-{i}")
        add(VOID.propertyPartition, partition)
        graph.add((partition, VOID.property, prop))
        graph.add((partition, VOID.triples, Literal(count)))
    for i, (datatype, count) in enumerate(sorted(stats.datatype_counts.items()), 1):
        partition = URIRef(f"{base}#datatype-{i}")
        add(VOID_EXT.datatypePartition, partition)
        graph.add((partition, VOID_EXT.datatype, datatype))
        graph.add((partition, VOID.triples, Literal(count)))
    for i, (language, count) in enumerate(sorted(stats.language_counts.items()), 1):
        partition = URIRef(f"{base}#language-{i}")
        add(VOID_EXT.languagePartition, partition)
        graph.add((partition, VOID_EXT.language, Literal(language)))
        graph.add((partition, VOID.triples, Literal(count)))
    # Controlled vocabularies are not void:vocabulary, which is for the ones that
    # define properties and classes. Other datasets are the namespaces that other
    # properties point to outside the dataset's URI space. A linkset has one
    # property and one target.
    controlled = {key: n for key, n in stats.linkset_counts.items() if _is_iri(key[1])}
    links = {**{key: n for key, n in stats.link_counts.items() if _is_iri(key[1])}, **controlled}
    targets = {}
    for kind, keys in (("controlled-vocabulary", controlled), ("linked-dataset", links)):
        for i, namespace in enumerate(sorted({namespace for _, namespace in keys} - set(targets)), 1):
            targets[namespace] = URIRef(f"{base}#{kind}-{i}")
            graph.add((targets[namespace], RDF.type, VOID.Dataset))
            graph.add((targets[namespace], VOID.uriSpace, Literal(namespace)))
    for i, ((prop, namespace), count) in enumerate(sorted(links.items()), 1):
        linkset = URIRef(f"{base}#linkset-{i}")
        add(VOID.subset, linkset)
        graph.add((linkset, RDF.type, VOID.Linkset))
        graph.add((linkset, VOID.subjectsTarget, dataset))
        graph.add((linkset, VOID.objectsTarget, targets[namespace]))
        graph.add((linkset, VOID.linkPredicate, prop))
        graph.add((linkset, VOID.triples, Literal(count)))
    # Understandability (Zaveri et al.): how many entities have a display name.
    labels = stats.labels
    if labels and labels[1] and LABEL_PATH:
        metric = URIRef(f"{base}#label-coverage")
        graph.add((metric, RDF.type, DQV.Metric))
        graph.add((metric, SKOS.definition, Literal(
            "Share of the entities that have a display name, found by following the "
            "properties " + " / ".join(f"<{p}>" for p in LABEL_PATH) + ".", lang="en")))
        graph.add((metric, DQV.expectedDataType, XSD.decimal))
        measurement = URIRef(f"{base}#label-coverage-measurement")
        add(DQV.hasQualityMeasurement, measurement)
        graph.add((measurement, RDF.type, DQV.QualityMeasurement))
        graph.add((measurement, DQV.computedOn, dataset))
        graph.add((measurement, DQV.isMeasurementOf, metric))
        graph.add((measurement, DQV.value, Literal(f"{labels[0] / labels[1]:.4f}", datatype=XSD.decimal)))
    return graph
