# tests/test_html_renderer.py

from datetime import date
from src import html_renderer
from src.html_renderer import entity_citation


def test_entity_citation(monkeypatch):
    monkeypatch.setattr(html_renderer, "DATASET", {
        "title": "A graph", "creators": ["Lovelace, Ada", "Byron, Anne"], "version": "1.0", "date": date(2026, 12, 4),
        "identifier": "",
    })
    assert entity_citation("Vase", "ex:Thing") == "Lovelace, Ada; Byron, Anne (2026): Vase [ex:Thing]. In: A graph, version 1.0."
    assert entity_citation(None, "ex:Thing") == "Lovelace, Ada; Byron, Anne (2026): [ex:Thing]. In: A graph, version 1.0."
    monkeypatch.setitem(html_renderer.DATASET, "identifier", "https://doi.org/10.5281/zenodo.1")
    assert entity_citation("Vase", None).endswith("In: A graph, version 1.0, https://doi.org/10.5281/zenodo.1.")

    monkeypatch.setattr(html_renderer, "DATASET", {"title": "A graph", "creators": [], "version": "", "date": "", "identifier": ""})
    assert entity_citation("Vase", None) == "Vase. In: A graph."

    monkeypatch.setattr(html_renderer, "DATASET", {"title": "", "creators": [], "version": "", "date": "2026", "identifier": ""})
    assert entity_citation("Vase", "ex:Thing") == "(2026): Vase [ex:Thing]."


def test_contrast_and_text_on():
    from src.html_renderer import contrast, text_on
    assert round(contrast("#000000", "#ffffff"), 2) == 21
    assert round(contrast("#0076e4", "#ffffff"), 2) == 4.46
    assert text_on("#3bd3e7") == "#000000" and text_on("#2b6fd0") == "#ffffff"
    # Black or white always reaches AA, whatever the background.
    assert min(contrast(c, text_on(c)) for c in ("#777777", "#808080", "#ff0000", "#00ff00", "#0000ff")) >= 4.5


def test_entity_without_fragment_is_the_shard_default(tmp_path):
    """With one entity per shard the anchor is empty: the page must show it without a fragment."""
    from rdflib import Graph, Literal, URIRef, RDFS
    from src.entity_model import Entity
    from src.html_renderer import HTMLRenderer
    from src.path_resolver import Plan, set_plan, shard_of
    from src.settings import TEMPLATES_DIR
    set_plan(Plan())
    uri = URIRef("https://example.org/item/1")
    graph = Graph()
    graph.add((uri, RDFS.label, Literal("Item")))
    shard, anchor = shard_of(uri)
    assert anchor == ""
    html = HTMLRenderer(TEMPLATES_DIR, tmp_path).render_shard(shard, [Entity(uri, graph)])
    assert '<article class="entity default" data-uri="https://example.org/item/1">' in html
    assert 'id=""' not in html
