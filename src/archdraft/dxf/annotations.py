"""Annotation helpers — north arrow, section markers, general notes."""

from ezdxf.enums import TextEntityAlignment


def draw_north_arrow(msp, writer, x, y):
    """Draw a north arrow symbol."""
    r = writer.rules.rules["symbols"]["north_arrow_radius_mm"]
    msp.add_circle(center=(x, y), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((x, y - r), (x, y + r), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((x, y + r), (x - r * 0.3, y + r * 0.5), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((x, y + r), (x + r * 0.3, y + r * 0.5), dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_text("N", height=writer.text_h("title_small"),
                 dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
        (x, y + r + 500), align=TextEntityAlignment.MIDDLE_CENTER
    )


def draw_section_markers(msp, writer, model):
    """Draw section cut lines and marker bubbles."""
    if not model.sections:
        return
    walls = model.walls
    if not walls:
        return
    r = writer.rules.rules["symbols"]["section_mark_radius_mm"]
    for sec in model.sections:
        (x1, y1), (x2, y2) = sec.section.cut_line
        msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": "A-ANNO-SYMB"})
        for px, py in [(x1, y1), (x2, y2)]:
            msp.add_circle(center=(px, py), radius=r, dxfattribs={"layer": "A-ANNO-SYMB"})
            msp.add_text(sec.section.label, height=writer.text_h("section_mark"),
                         dxfattribs={"layer": "A-ANNO-SYMB"}).set_placement(
                (px, py), align=TextEntityAlignment.MIDDLE_CENTER
            )


def draw_general_notes(msp, writer):
    """Draw standard general notes block."""
    notes = [
        "GENERAL NOTES:",
        "1. ALL DIMENSIONS ARE IN MILLIMETERS (mm) UNLESS NOTED OTHERWISE.",
        "2. DO NOT SCALE DRAWINGS. USE FIGURED DIMENSIONS ONLY.",
        "3. CONTRACTOR TO VERIFY ALL DIMENSIONS AND CONDITIONS ON SITE.",
        "4. ALL WORK SHALL COMPLY WITH LOCAL BUILDING CODES AND REGULATIONS.",
        "5. REFER TO STRUCTURAL DRAWINGS FOR REINFORCEMENT AND FOUNDATION DETAILS.",
        "6. REFER TO MEP DRAWINGS FOR SERVICES COORDINATION.",
        "7. AI-GENERATED DRAFT — PROFESSIONAL REVIEW REQUIRED BEFORE CONSTRUCTION.",
    ]
    nx, ny = 2000, 8000
    th = writer.text_h("general_note")
    for i, note in enumerate(notes):
        msp.add_text(note, height=th, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement(
            (nx, ny - i * 600)
        )
