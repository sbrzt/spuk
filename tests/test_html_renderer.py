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
