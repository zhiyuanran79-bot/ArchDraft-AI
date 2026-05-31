"""Schedule table drawing utility."""

from ezdxf.enums import TextEntityAlignment


def draw_table(msp, title, headers, rows, col_widths, x_start, y_start, th_t, th_h, th_b):
    """Draw a professional schedule table. Returns y position after table."""
    row_h = 1000
    header_h = 1200
    title_h = 1500

    # Title
    msp.add_text(title, height=th_t, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
        (x_start, y_start), align=TextEntityAlignment.MIDDLE_LEFT
    )
    y = y_start - title_h

    total_w = sum(col_widths)
    # Header row
    x = x_start
    for ci, (hdr, cw) in enumerate(zip(headers, col_widths)):
        if ci == 0:
            msp.add_line((x, y), (x + total_w, y), dxfattribs={"layer": "A-SCHD-HEAD"})
            msp.add_line((x, y - header_h), (x + total_w, y - header_h), dxfattribs={"layer": "A-SCHD-HEAD"})
        msp.add_line((x, y), (x, y - header_h), dxfattribs={"layer": "A-SCHD-HEAD"})
        msp.add_text(hdr, height=th_h, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
            (x + cw / 2, y - header_h / 2), align=TextEntityAlignment.MIDDLE_CENTER
        )
        x += cw
    msp.add_line((x, y), (x, y - header_h), dxfattribs={"layer": "A-SCHD-HEAD"})
    y -= header_h

    # Data rows
    for ri, row in enumerate(rows):
        ry = y - row_h
        msp.add_line((x_start, y), (x_start + total_w, y), dxfattribs={"layer": "A-SCHD-LINE"})
        msp.add_line((x_start, ry), (x_start + total_w, ry), dxfattribs={"layer": "A-SCHD-LINE"})
        x = x_start
        for cell, cw in zip(row, col_widths):
            msp.add_line((x, y), (x, ry), dxfattribs={"layer": "A-SCHD-LINE"})
            msp.add_text(str(cell), height=th_b, dxfattribs={"layer": "A-SCHD-TEXT"}).set_placement(
                (x + cw / 2, ry + row_h / 2), align=TextEntityAlignment.MIDDLE_CENTER
            )
            x += cw
        msp.add_line((x, y), (x, ry), dxfattribs={"layer": "A-SCHD-LINE"})
        y = ry
        if ri > 20:
            break

    return y - 500
