# src/entity_model.py

from rdflib import Graph, URIRef, Literal
from functools import cached_property
from rdflib import RDF
from typing import List, Optional, Tuple, Generator, Set
from pathlib import Path
from src.path_resolver import entity_href, shard_of
from src.settings import LABEL_PATH, TYPE_PROPERTY


TYPE_PROPERTIES = {RDF.type, URIRef(TYPE_PROPERTY)}


def follow_path(graph: Graph, start: URIRef, path: List[str]) -> Optional[str]:
    nodes = [start]
    for prop in path:
        nodes = [o for node in nodes for o in graph.objects(node, URIRef(prop))]
    literals = sorted(str(node) for node in nodes if isinstance(node, Literal))
    return literals[0] if path and literals else None


class Entity:

    def __init__(
        self, 
        uri: URIRef, 
        graph: Graph,
        subject_triples: List[Tuple] = None,
        object_triples: List[Tuple] = None
        ):
        self.uri = uri
        self.graph = graph
        self.subject_triples: List[Tuple] = (
            subject_triples if subject_triples is not None else list(graph.triples((uri, None, None)))
        )
        self.object_triples: List[Tuple] = (
            object_triples if object_triples is not None else list(graph.triples((None, None, uri)))
        )

    @cached_property
    def types(self) -> List[str]:
        # rdf:type first, so that classes come before the values of type_property.
        typed = sorted(
            (p != RDF.type, str(o)) for _, p, o in self.subject_triples
            if p in TYPE_PROPERTIES and isinstance(o, URIRef)
        )
        return list(dict.fromkeys(uri for _, uri in typed))

    @cached_property
    def label(self) -> Optional[str]:
        return follow_path(self.graph, self.uri, LABEL_PATH)

    @property
    def triple_count(self) -> int:
        return len(self.subject_triples) + len(self.object_triples)

    @property
    def related_entity_count(self) -> int:
        return len(self.get_related_entities())

    @property
    def subject_triple_count(self) -> int:
        return len(self.subject_triples)

    @property
    def object_triple_count(self) -> int:
        return len(self.object_triples)

    @property
    def fragment(self) -> str:
        """Identifies this entity inside its shard's HTML page."""
        return shard_of(self.uri)[1]

    @property
    def href(self) -> str:
        return entity_href(self.uri)

    def get_predicates_objects(self) -> List[Tuple]:
        return [(p, o) for (_, p, o) in self.subject_triples]

    def get_subjects_predicates(self) -> List[Tuple]:
        return [(s, p) for (s, p, _) in self.object_triples]

    @cached_property
    def _related_entities(self) -> List[URIRef]:
        related = set()
        for (_, p, o) in self.subject_triples:
            if p != RDF.type:
                if isinstance(o, URIRef) and (o, None, None) in self.graph:
                    related.add(o)
        for (s, _, _) in self.object_triples:
            if isinstance(s, URIRef):
                related.add(s)
        return list(related)

    def get_related_entities(self) -> List[URIRef]:
        return self._related_entities

    @cached_property
    def _subgraph(self) -> Graph:
        subgraph = Graph(bind_namespaces="none")
        for prefix, namespace in self.graph.namespaces():
            subgraph.bind(prefix, namespace, override=False)
        for triple in self.subject_triples + self.object_triples:
            subgraph.add(triple)
        return subgraph

    def get_entity_subgraph(self) -> Graph:
        return self._subgraph

    def to_turtle(self) -> str:
        return self.get_entity_subgraph().serialize(format="turtle")


def get_entity_uris(graph: Graph) -> List[URIRef]:
    return sorted({s for s in graph.subjects() if isinstance(s, URIRef)})


def get_entities(graph: Graph) -> Generator[Entity, None, None]:
    for uri in get_entity_uris(graph):
        yield Entity(uri, graph)
