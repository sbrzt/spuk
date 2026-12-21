# src/stats_collector.py

import re
from os.path import commonprefix
from rdflib import BNode, Graph, Literal, URIRef, RDF
from rdflib.namespace import XSD, split_uri
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from src.settings import CONTROLLED_VOCABULARY_PROPERTIES, N_OBJECTS

CONTROLLED_PROPERTIES = {URIRef(p) for p in CONTROLLED_VOCABULARY_PROPERTIES}


@dataclass
class GraphStats:
    total_triples: int
    unique_entities: Set[URIRef]   # IRI subjects in uri_space (VoID entities); all IRI subjects if unknown
    unique_properties: Set[URIRef]
    unique_classes: Set[URIRef]
    unique_vocabularies: Set[str]  # namespaces of properties, classes and values of CONTROLLED_PROPERTIES
    schema_vocabularies: Set[str]  # namespaces of properties and classes only
    top_entities: List[tuple]
    top_properties: List[tuple]
    top_classes: List[tuple]
    top_vocabularies: List[tuple]
    property_counts: Counter       # triples per property, rdf:type included
    class_entity_counts: Counter   # entities per class
    linkset_counts: Counter        # triples per (controlled property, vocabulary outside the graph)
    uri_space: str                 # namespace of the dataset's own IRIs, "" if unknown
    link_counts: Counter           # triples per (other property, namespace outside uri_space)
    distinct_subjects: int
    distinct_objects: int
    distinct_literals: int
    distinct_blank_nodes: int
    datatype_counts: Counter       # triples per literal datatype
    language_counts: Counter       # triples per language tag
    dangling_iris: List[URIRef]    # IRIs in uri_space used as objects but never described
    example_resources: List[URIRef]
    top_languages: List[tuple]
    top_datatypes: List[tuple]
    top_linked_datasets: List[tuple]  # namespaces outside uri_space, by triples pointing to them
    # Filled in by the build once the shards are written:
    class_properties: Counter = field(default_factory=Counter)  # entities per (class, property they use)
    labels: Optional[Tuple[int, int]] = None                   # (entities with a display name, entities)


def extract_namespace(uri: URIRef) -> str:
    # Everything up to the last "/" or "#", as in VoID. A trailing one belongs to
    # the local name: https://sws.geonames.org/3181928/ is in https://sws.geonames.org/
    match = re.match(r".*[/#]", str(uri).rstrip("/#"))
    return match[0] if match else str(uri).split(":")[0]


def common_uri_space(uris: List[URIRef]) -> str:
    """The longest namespace that all `uris` (sorted) share, or "" if it is not even a host."""
    if not uris:
        return ""
    match = re.match(r"[^:/]+://[^/]+/(?:.*[/#])?", commonprefix([str(uris[0]), str(uris[-1])]))
    return match[0] if match else ""


def class_property_counts(entities) -> Counter:
    """Entities per (class, property): how many entities of each class use each property."""
    counts = Counter()
    for entity in entities:
        classes = {o for _, p, o in entity.subject_triples if p == RDF.type and isinstance(o, URIRef)}
        properties = {p for _, p, _ in entity.subject_triples if p != RDF.type}
        counts.update((cls, prop) for cls in classes for prop in properties)
    return counts


def make_shortener(graph: Graph):
    prefixes = {str(ns): prefix for prefix, ns in graph.namespaces()}

    def shorten(uri) -> str:
        uri_str = str(uri)
        if uri_str in prefixes:
            return f"{prefixes[uri_str]}:"
        try:
            ns, term = split_uri(uri_str)
        except ValueError:
            return uri_str
        return f"{prefixes[ns]}:{term}" if ns in prefixes else uri_str

    return shorten


def shorten_top(graph: Graph, counter: Counter) -> List[tuple]:
    shorten = make_shortener(graph)
    return [(shorten(uri), count) for uri, count in counter.most_common(N_OBJECTS)]


def collect_graph_stats(graph: Graph, uri_space: str = "") -> GraphStats:
    """
    One pass over the graph. With a `uri_space` (the namespace of the dataset's
    own IRIs) it also counts links to other datasets and dangling IRIs.
    """
    entities = set()
    properties = set()
    classes = set()
    entity_counter = Counter()
    property_counter = Counter()
    class_counter = Counter()
    class_entity_counter = Counter()
    model_counter = Counter()
    controlled_counter = Counter()
    link_counter = Counter()
    datatype_counter = Counter()
    language_counter = Counter()
    blank_subjects, blank_objects, iri_objects = set(), set(), set()
    # ponytail: literals are counted by hash (~50 bytes each, rare 64-bit
    # collisions undercount by one); a HyperLogLog sketch if that is too much.
    literal_hashes = set()
    for s, p, o in graph:
        if isinstance(s, URIRef):
            entities.add(s)
            entity_counter[s] += 1
        elif isinstance(s, BNode):
            blank_subjects.add(s)
        if isinstance(o, Literal):
            literal_hashes.add(hash(o))
            # RDF 1.1: plain literals are xsd:string, tagged ones rdf:langString.
            datatype_counter[o.datatype or (RDF.langString if o.language else XSD.string)] += 1
            if o.language:
                language_counter[o.language.lower()] += 1
        elif isinstance(o, BNode):
            blank_objects.add(o)
        else:
            iri_objects.add(o)
            if uri_space and p != RDF.type and p not in CONTROLLED_PROPERTIES and not o.startswith(uri_space):
                link_counter[p, extract_namespace(o)] += 1
        if p == RDF.type:
            classes.add(o)
            class_counter[o] += 1
            if isinstance(o, URIRef):
                model_counter[extract_namespace(o)] += 1
                if isinstance(s, URIRef):
                    class_entity_counter[o] += 1
        properties.add(p)
        property_counter[p] += 1
        model_counter[extract_namespace(p)] += 1
        if p in CONTROLLED_PROPERTIES and isinstance(o, URIRef):
            controlled_counter[p, o] += 1
    schema_vocabularies = set(model_counter)
    linkset_counter = Counter()
    for (p, term), n in controlled_counter.items():
        namespace = extract_namespace(term)
        model_counter[namespace] += n
        if term not in entities:
            linkset_counter[p, namespace] += n
    # Objects in a vocabulary are terms of it, not links to another dataset.
    link_counter = Counter({key: n for key, n in link_counter.items() if key[1] not in schema_vocabularies})
    dangling = sorted(o for o in iri_objects if uri_space and o.startswith(uri_space) and o not in entities and o not in classes)
    untyped_properties = Counter({p: n for p, n in property_counter.items() if p != RDF.type})
    linked_datasets = Counter()
    for (_, namespace), n in link_counter.items():
        linked_datasets[URIRef(namespace)] += n
    return GraphStats(
        total_triples=len(graph),
        unique_entities={e for e in entities if e.startswith(uri_space)},
        unique_properties=properties,
        unique_classes=classes,
        unique_vocabularies=set(model_counter.keys()),
        schema_vocabularies=schema_vocabularies,
        top_entities=shorten_top(graph, entity_counter),
        top_properties=shorten_top(graph, untyped_properties),
        top_classes=shorten_top(graph, class_counter),
        top_vocabularies=shorten_top(graph, model_counter),
        property_counts=property_counter,
        class_entity_counts=class_entity_counter,
        linkset_counts=linkset_counter,
        uri_space=uri_space,
        link_counts=link_counter,
        distinct_subjects=len(entities) + len(blank_subjects),
        distinct_objects=len(iri_objects) + len(blank_objects) + len(literal_hashes),
        distinct_literals=len(literal_hashes),
        distinct_blank_nodes=len(blank_subjects | blank_objects),
        datatype_counts=datatype_counter,
        language_counts=language_counter,
        dangling_iris=dangling,
        example_resources=[uri for uri, _ in entity_counter.most_common(N_OBJECTS)],
        top_languages=language_counter.most_common(N_OBJECTS),
        top_datatypes=shorten_top(graph, datatype_counter),
        top_linked_datasets=shorten_top(graph, linked_datasets),
    )



CARDS = {
    "triples": ("Triples", lambda stats: stats.total_triples),
    "entities": ("Entities", lambda stats: len(stats.unique_entities)),
    "subjects": ("Distinct subjects", lambda stats: stats.distinct_subjects),
    "objects": ("Distinct objects", lambda stats: stats.distinct_objects),
    "properties": ("Properties", lambda stats: len(stats.unique_properties)),
    "classes": ("Classes", lambda stats: len(stats.unique_classes)),
    "vocabularies": ("Vocabularies", lambda stats: len(stats.unique_vocabularies)),
    "literals": ("Distinct literals", lambda stats: stats.distinct_literals),
    "languages": ("Languages", lambda stats: len(stats.language_counts)),
    "linked_datasets": ("Linked datasets", lambda stats: len({ns for _, ns in stats.link_counts})),
    # Rounded down, so that 100% means every entity.
    "label_coverage": ("Entities with a name", lambda stats: (
        f"{100 * stats.labels[0] // stats.labels[1]}%" if stats.labels and stats.labels[1] else "n/a"
    )),
}

TOP_STATS = (
    "top_entities", "top_properties", "top_classes", "top_vocabularies",
    "top_languages", "top_datatypes", "top_linked_datasets",
)


def build_index_cards(stats: GraphStats, names: List[str]) -> List[Dict]:
    unknown = [name for name in names if name not in CARDS]
    if unknown:
        raise ValueError(f"Unknown index card(s) {unknown}; available: {sorted(CARDS)}")
    return [{"label": CARDS[name][0], "value": CARDS[name][1](stats)} for name in names]


LABEL_CASES = {"upper": str.upper, "lower": str.lower}


def format_label(label: str, config: Dict) -> str:
    label = label.rstrip(config.get("label_strip", ""))
    case = config.get("label_case")
    if case is None:
        return label
    if case not in LABEL_CASES:
        raise ValueError(f"Unknown label_case '{case}'; available: {sorted(LABEL_CASES)}")
    return LABEL_CASES[case](label)


def build_index_charts(graph: Graph, stats: GraphStats, configs: List[Dict]) -> List[Dict]:
    charts = []
    for config in configs:
        stat = config["stat"]
        if stat in TOP_STATS:
            data = getattr(stats, stat)
        elif stat == "count_by_object":
            data = shorten_top(graph, Counter(graph.objects(None, URIRef(config["predicate"]))))
        else:
            raise ValueError(f"Unknown chart stat '{stat}'; available: {[*TOP_STATS, 'count_by_object']}")
        if data:
            data = [(format_label(label, config), count) for label, count in data]
            title = config.get("title", stat).replace("{top}", data[0][0])
            charts.append({"stat": stat, "title": title, "data": data})
    return charts
