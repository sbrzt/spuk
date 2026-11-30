# src/stats_collector.py

import re
from rdflib import Graph, URIRef, RDF
from rdflib.namespace import split_uri
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Set
from src.settings import CONTROLLED_VOCABULARY_PROPERTIES, N_OBJECTS

CONTROLLED_PROPERTIES = {URIRef(p) for p in CONTROLLED_VOCABULARY_PROPERTIES}


@dataclass
class GraphStats:
    total_triples: int
    unique_entities: Set[URIRef]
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


def extract_namespace(uri: URIRef) -> str:
    # Everything up to the last "/" or "#", as in VoID. A trailing one belongs to
    # the local name: https://sws.geonames.org/3181928/ is in https://sws.geonames.org/
    match = re.match(r".*[/#]", str(uri).rstrip("/#"))
    return match[0] if match else str(uri).split(":")[0]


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


def collect_graph_stats(graph: Graph) -> GraphStats:
    entities = set()
    properties = set()
    classes = set()
    entity_counter = Counter()
    property_counter = Counter()
    class_counter = Counter()
    class_entity_counter = Counter()
    model_counter = Counter()
    controlled_counter = Counter()
    for s, p, o in graph:
        if isinstance(s, URIRef):
            entities.add(s)
            entity_counter[s] += 1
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
    untyped_properties = Counter({p: n for p, n in property_counter.items() if p != RDF.type})
    return GraphStats(
        total_triples=len(graph),
        unique_entities=entities,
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
    )



CARDS = {
    "triples": ("Triples", lambda stats: stats.total_triples),
    "entities": ("Entities", lambda stats: len(stats.unique_entities)),
    "properties": ("Properties", lambda stats: len(stats.unique_properties)),
    "classes": ("Classes", lambda stats: len(stats.unique_classes)),
    "vocabularies": ("Vocabularies", lambda stats: len(stats.unique_vocabularies)),
}

TOP_STATS = ("top_entities", "top_properties", "top_classes", "top_vocabularies")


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
            charts.append({"stat": stat, "title": title, "type": config.get("type", "bar"), "data": data})
    return charts
