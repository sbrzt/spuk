# src/chart.py

"""Figures drawn at build time as inline SVG: Python standard library only, no JavaScript.

Overview bar charts, after valar's charts (valar/chart.py): one row per item, in the
given order, its label on top, its bar below, the value after the bar. Horizontal
positions are percentages and the SVG has no viewBox, so the chart fills any width while
its text keeps its size; on narrow screens a long label is cut at the edge, and its
<title> (shown on hover) and the accessible name still hold it in full.

Entity graphs: the entity in the middle, the subjects of its incoming statements on the
left, the objects of its outgoing ones on the right, one row per statement with the
property above its node. Colours and fonts come from style.css (.graph).
"""

from html import escape

ROW = 46          # pitch of one item: label line, bar, gap
LABEL_Y = 15      # label baseline, from the top of its row
BAR_Y, BAR = 22, 14
SCALE = 80        # the longest bar takes this % of the width, leaving room for its value
STYLE = (
    'text{font:400 12px "IBM Plex Sans",system-ui,sans-serif;font-variant-numeric:tabular-nums;fill:#252b33}'
    ".value{fill:#000;font-weight:600}"
    ".hit{fill:transparent}"
    "g:hover>.hit{fill:#e9ecef}"
)


def bar_chart_svg(data: list, title: str, color: str) -> str:
    """`data`: (label, count) pairs. The title and every pair make the chart's accessible name."""
    peak = max((n for _, n in data), default=0) or 1
    name = " ".join(title.split()) + ": " + ", ".join(f"{label} {n:,}" for label, n in data)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="chart" role="img" aria-label="{escape(name)}" '
        f'width="100%" height="{max(len(data), 1) * ROW}">',
        f"<style>{STYLE}.bar{{fill:{escape(color)}}}</style>",
    ]
    for i, (label, n) in enumerate(data):
        y = i * ROW
        width = n / peak * SCALE
        # The whole row is the hover target, so short bars are easy to hit.
        out.append(f"<g><title>{escape(str(label))}: {n:,}</title>")
        out.append(f'<rect class="hit" width="100%" y="{y}" height="{ROW}"/>')
        out.append(f'<text x="2" y="{y + LABEL_Y}">{escape(str(label))}</text>')
        if n > 0:
            out.append(f'<rect class="bar" x="2" y="{y + BAR_Y}" width="{width:.2f}%" height="{BAR}" rx="3"/>')
        out.append(f'<text class="value" x="{width:.2f}%" dx="8" y="{y + BAR_Y + BAR / 2}" dy="0.35em">{n:,}</text>')
        out.append("</g>")
    return "".join(out) + "</svg>"


# Entity graph: a column of nodes each side of the entity, edges in the gaps between.
SIDE, CENTRE, GAP = 220, 180, 56      # widths: side node, entity node, edge zone
NODE_H, LINE = 24, 14                 # node box height; property line above it
STEP = LINE + NODE_H + 10             # pitch of one statement
PAD = 4
CHAR = 6.6                            # average glyph width at 12px, for fitting labels
MAX_ROWS = 12                         # statements drawn per side; the tables list them all


def _clip(text: str, width: float) -> str:
    text = " ".join(text.split())
    chars = int((width - 16) / CHAR)
    return text if len(text) <= chars else text[: chars - 1].rstrip() + "…"


def _arrow(x: float, y: float) -> str:
    return f'<path class="arrow" d="M{x - 7} {y - 4:.1f}L{x} {y:.1f}L{x - 7} {y + 4:.1f}z"/>'


def entity_graph_svg(label: str, outgoing: list, incoming: list, total_out: int, total_in: int) -> str:
    """`outgoing`: (property, object, is_literal); `incoming`: (subject, property); all labels.

    At most MAX_ROWS statements a side are drawn, then a line counting the others
    (`total_out` / `total_in` statements in all).
    """
    left, right = incoming[:MAX_ROWS], outgoing[:MAX_ROWS]
    left_more, right_more = total_in - len(left), total_out - len(right)
    rows = lambda drawn, more: len(drawn) + (more > 0)
    height = max(rows(left, left_more), rows(right, right_more), 1) * STEP + 2 * PAD
    mid = height / 2
    centre_x = PAD + (SIDE + GAP if left else 0)
    right_x = centre_x + CENTRE + GAP
    width = (right_x + SIDE if right else centre_x + CENTRE) + PAD
    name = (f"Graph of {label}: {total_out:,} outgoing and {total_in:,} incoming statements"
            + (f", up to {MAX_ROWS} each way drawn" if max(total_out, total_in) > MAX_ROWS else "")
            + ". The tables list them all.")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" class="graph" role="img" aria-label="{escape(name)}" '
           f'width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" '
           # Shrinks with its card down to 80%, text at 9.6px; narrower, the card scrolls.
           f'style="min-width: {0.8 * width:.0f}px">']

    def node(x, y_mid, text, kind):
        rounded = ' rx="12"' if kind == "node" else ""
        return (f'<rect class="{kind}" x="{x}" y="{y_mid - NODE_H / 2:.1f}" width="{SIDE}" height="{NODE_H}"{rounded}/>'
                f'<text x="{x + 10}" y="{y_mid:.1f}" dy="0.35em">{escape(_clip(text, SIDE))}</text>')

    def incoming_row(row, y_mid):
        """(statement, property, marks) of one incoming statement."""
        subject, prop = row
        edge_x = PAD + SIDE
        edge = f'<path class="edge" d="M{edge_x} {y_mid:.1f}C{edge_x + GAP / 2} {y_mid:.1f} {centre_x - GAP / 2} {mid:.1f} {centre_x - 1} {mid:.1f}"/>'
        return f"{subject} {prop} {label}", prop, edge + node(PAD, y_mid, subject, "node")

    def outgoing_row(row, y_mid):
        prop, value, is_literal = row
        edge_x = centre_x + CENTRE
        edge = f'<path class="edge" d="M{edge_x} {mid:.1f}C{edge_x + GAP / 2} {mid:.1f} {right_x - GAP / 2} {y_mid:.1f} {right_x - 1} {y_mid:.1f}"/>'
        return f"{label} {prop} {value}", prop, edge + _arrow(right_x - 1, y_mid) + node(right_x, y_mid, value, "literal" if is_literal else "node")

    def column(drawn, more, x, anchor, draw_row):
        """Rows centred on the entity; `x` and `anchor` place the property lines and the count."""
        top = mid - rows(drawn, more) * STEP / 2
        for i, row in enumerate(drawn):
            y_mid = top + i * STEP + LINE + NODE_H / 2
            statement, prop, marks = draw_row(row, y_mid)
            out.append(f'<g><title>{escape(statement)}</title>{marks}<text class="property" x="{x}" '
                       f'y="{y_mid - NODE_H / 2 - 4:.1f}" text-anchor="{anchor}">{escape(_clip(prop, SIDE))}</text></g>')
        if more:
            y_mid = top + len(drawn) * STEP + LINE + NODE_H / 2
            out.append(f'<text class="property" x="{x}" y="{y_mid:.1f}" dy="0.35em" text-anchor="{anchor}">and {more:,} more</text>')

    column(left, left_more, PAD + SIDE, "end", incoming_row)
    column(right, right_more, right_x, "start", outgoing_row)
    if left:  # incoming edges all end at the entity: one arrowhead
        out.append(_arrow(centre_x - 1, mid))
    out.append(f'<g><title>{escape(label)}</title><rect class="centre" x="{centre_x}" y="{mid - 16:.1f}" width="{CENTRE}" height="32" rx="16"/>')
    out.append(f'<text class="centre-label" x="{centre_x + CENTRE / 2}" y="{mid:.1f}" dy="0.35em" text-anchor="middle">{escape(_clip(label, CENTRE))}</text></g>')
    return "".join(out) + "</svg>"
