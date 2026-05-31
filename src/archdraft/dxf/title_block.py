"""Title block drawing — bottom-right corner of A1 sheet."""

from datetime import datetime

from ezdxf.enums import TextEntityAlignment


def add_title_block(msp, rules, scale, sheet_number, sheet_name, drawing_title):
    """Add a professional title block at bottom-right of A1 sheet."""
    tb = rules.rules["title_block"]

    # Sheet border (A1: 84100 x 59400)
    msp.add_line((2000, 2000), (82100, 2000), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((82100, 2000), (82100, 57400), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((82100, 57400), (2000, 57400), dxfattribs={"layer": "A-TTLB-BORD"})
    msp.add_line((2000, 57400), (2000, 2000), dxfattribs={"layer": "A-TTLB-BORD"})

    # Title block area: right-bottom, 30000 x 8000
    tbx, tby = 51100, 2000
    tbw, tbh = 30000, 8000
    rows = 4
    row_h = tbh / rows
    col_w = [12000, 4000, 5000, 4000, 5000]
    x_pos = [tbx]
    for w in col_w:
        x_pos.append(x_pos[-1] + w)

    # Draw grid
    for r in range(rows + 1):
        hy = tby + r * row_h
        msp.add_line((tbx, hy), (tbx + tbw, hy), dxfattribs={"layer": "A-TTLB-LINE"})
    for x in x_pos:
        msp.add_line((x, tby), (x, tby + tbh), dxfattribs={"layer": "A-TTLB-LINE"})

    th = rules.get_text_height("title_small")
    mh = rules.get_text_height("title_medium")

    cells = [
        (3, 0, 1, tb["project_name"], "A-TTLB-TEXT"),
        (3, 1, 2, sheet_number, "A-TTLB-TEXT"),
        (3, 3, 2, f"REV: {tb['revision']}", "A-TTLB-TEXT"),
        (2, 0, 1, drawing_title, "A-TTLB-TEXT"),
        (2, 1, 2, sheet_name, "A-TTLB-TEXT"),
        (2, 3, 2, f"SCALE: {scale}", "A-TTLB-TEXT"),
        (1, 0, 1, f"DRAWN: {tb['drawn_by']}", "A-TTLB-TEXT"),
        (1, 1, 2, f"DATE: {datetime.now().strftime('%Y-%m-%d')}", "A-TTLB-TEXT"),
        (1, 3, 2, f"UNITS: {tb['units']}", "A-TTLB-TEXT"),
        (0, 0, 1, f"CHKD: {tb['checked_by']}", "A-TTLB-TEXT"),
        (0, 1, 2, f"APPD: {tb['approved_by']}", "A-TTLB-TEXT"),
        (0, 3, 2, tb.get("revision_description", ""), "A-TTLB-TEXT"),
    ]
    for row, col, cspan, text, layer in cells:
        cx = x_pos[col] + sum(col_w[col : col + cspan]) / 2
        cy = tby + row_h * (row + 0.5)
        h = mh if row == 3 else th
        msp.add_text(text, height=h, dxfattribs={"layer": layer}).set_placement(
            (cx, cy), align=TextEntityAlignment.MIDDLE_CENTER
        )
