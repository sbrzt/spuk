# tests/test_entity_model.py

import pytest
from rdflib import Graph, URIRef, Namespace, Literal
from src.entity_model import Entity, follow_path

EX = Namespace("http://example.org/")


@pytest.fixture
def sample_graph():
    g = Graph()
    g.add((URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), EX.type, EX.Type))
    g.add((URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), EX.label, Literal("Entity One")))
    g.add((URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), EX.relatedTo, URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2")))
    g.add((URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2"), EX.relatedTo, URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1")))
    g.add((URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2"), EX.label, Literal("Entity Two")))
    return g

def test_entity_init_and_predicate_object(sample_graph):
    entity = Entity(URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), sample_graph)
    po = entity.get_predicates_objects()

    assert (EX.type, EX.Type) in po
    assert (EX.label, Literal("Entity One")) in po
    assert (EX.relatedTo, URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2")) in po
    assert len(po) == 3


def test_entity_subject_predicate(sample_graph):
    entity = Entity(URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), sample_graph)
    sp = entity.get_subjects_predicates()

    assert (URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2"), EX.relatedTo) in sp
    assert len(sp) == 1


def test_related_entities(sample_graph):
    entity = Entity(URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), sample_graph)
    related = entity.get_related_entities()

    assert URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2") in related
    assert URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1") not in related


def test_subgraph_extraction(sample_graph):
    entity = Entity(URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), sample_graph)
    subg = entity.get_entity_subgraph()

    assert len(subg) == 4
    assert (URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1"), EX.type, EX.Type) in subg
    assert (URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/2"), EX.relatedTo, URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1")) in subg

def test_follow_path(sample_graph):
    one = URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1")
    assert follow_path(sample_graph, one, [str(EX.label)]) == "Entity One"
    assert follow_path(sample_graph, one, [str(EX.relatedTo), str(EX.label)]) == "Entity Two"
    assert follow_path(sample_graph, one, [str(EX.missing)]) is None
    assert follow_path(sample_graph, one, []) is None


def test_types_join_classes_and_type_property(sample_graph, monkeypatch):
    from rdflib import BNode, RDF
    from src import entity_model

    one = URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1")
    sample_graph.add((one, RDF.type, EX.Thing))
    sample_graph.add((one, RDF.type, EX.Type))
    sample_graph.add((one, RDF.type, BNode()))
    monkeypatch.setattr(entity_model, "TYPE_PROPERTIES", {RDF.type, EX.type})
    # Classes first; EX.Type is given by both properties but listed once.
    assert Entity(one, sample_graph).types == [str(EX.Thing), str(EX.Type)]
    sample_graph.add((one, EX.type, EX.Alpha))
    assert Entity(one, sample_graph).types == [str(EX.Thing), str(EX.Type), str(EX.Alpha)]
