from xml.etree import ElementTree
from src.chart import bar_chart_svg, entity_graph_svg, MAX_ROWS

SVG = "{http://www.w3.org/2000/svg}"


def test_bar_chart_is_wellformed_svg_with_data_in_its_name():
    root = ElementTree.fromstring(bar_chart_svg([("a <b>", 1200), ("c", 0), ("d", 300)], "Top\nthings & co", "#123456"))
    assert root.get("aria-label") == "Top things & co: a <b> 1,200, c 0, d 300"  # escaped in, parsed back out
    assert [t.text for t in root.iter(f"{SVG}title")] == ["a <b>: 1,200", "c: 0", "d: 300"]
    bars = [r.get("width") for r in root.iter(f"{SVG}rect") if r.get("class") == "bar"]
    assert bars == ["80.00%", "20.00%"]  # zero draws no bar; the longest takes 80%
    ElementTree.fromstring(bar_chart_svg([], "t", "red"))


def test_entity_graph_draws_capped_rows_each_side():
    outgoing = [("ex:p", f"ex:o{i}", i % 2 == 0) for i in range(MAX_ROWS + 3)]
    root = ElementTree.fromstring(entity_graph_svg("A & B", outgoing, [("ex:s", "ex:q")], 500, 1))
    titles = [t.text for t in root.iter(f"{SVG}title")]
    assert titles[0] == "ex:s ex:q A & B" and titles[1] == "A & B ex:p ex:o0" and titles[-1] == "A & B"
    assert len(titles) == 1 + MAX_ROWS + 1  # one incoming, MAX_ROWS outgoing, the entity
    assert "and 488 more" in [t.text for t in root.iter(f"{SVG}text")]
    assert "500 outgoing and 1 incoming" in root.get("aria-label")
    ElementTree.fromstring(entity_graph_svg("lonely", [], [], 0, 0))
