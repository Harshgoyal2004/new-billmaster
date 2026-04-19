"""
PDF Engine for BillMaster Cloud ERP.
Generates Delivery Order PDFs matching the reference black-and-white template.
"""
import io
from datetime import datetime
from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from reportlab.pdfgen import canvas as pdfcanvas

# ─── Page Constants ───────────────────────────────────────────────────────────
PAGE_W, PAGE_H = A4
MARGIN: float = 14 * mm
CONTENT_W: float = PAGE_W - 2 * MARGIN

# ─── Colors ───────────────────────────────────────────────────────────────────
BLACK = colors.black
GRAY_TEXT = colors.HexColor("#555555")
LIGHT_GRAY = colors.HexColor("#888888")
RED_WATERMARK = colors.HexColor("#CC0000")


# ─── Shared Helpers ───────────────────────────────────────────────────────────
def _para(
    text: str,
    size: float = 8,
    bold: bool = False,
    align: int = TA_LEFT,
    color=BLACK,
    leading: Optional[float] = None,
) -> Paragraph:
    return Paragraph(
        str(text),
        ParagraphStyle(
            "p",
            fontSize=size,
            fontName="Helvetica-Bold" if bold else "Helvetica",
            alignment=align,
            textColor=color,
            leading=leading or (size * 1.35),
        ),
    )


def _watermark(c: pdfcanvas.Canvas, text: str) -> None:
    c.saveState()
    c.setFont("Helvetica-Bold", 80)
    c.setFillColorRGB(0.75, 0.1, 0.1, alpha=0.09)
    c.translate(PAGE_W / 2, PAGE_H / 2)
    c.rotate(40)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def _hline(c: pdfcanvas.Canvas, y: float, lw: float = 0.5) -> None:
    """Draw a full-width horizontal separator line."""
    c.setLineWidth(lw)
    c.setStrokeColor(BLACK)
    c.line(MARGIN, y, MARGIN + CONTENT_W, y)


# ─── Section Drawers ─────────────────────────────────────────────────────────

def _draw_header(
    c: pdfcanvas.Canvas,
    co_name: str,
    co_addr: str,
    co_gst: str,
    co_phone: str,
    top_y: float,
) -> float:
    """Draw company header + jurisdiction notice. Returns y below separator."""
    lx = MARGIN + 3 * mm

    # Company name — large, bold
    c.setFont("Helvetica-Bold", 15)
    c.setFillColor(BLACK)
    c.drawString(lx, top_y - 9 * mm, co_name)

    # Address + contact line
    c.setFont("Helvetica", 7.5)
    c.setFillColor(GRAY_TEXT)
    c.drawString(lx, top_y - 14.5 * mm, co_addr[:80])

    if co_phone or co_gst:
        parts = filter(None, [
            f"GST: {co_gst}" if co_gst else "",
            f"Ph: {co_phone}" if co_phone else "",
        ])
        c.drawString(lx, top_y - 19 * mm, "  |  ".join(parts))

    # Jurisdiction notice — small box, top-right
    jw, jh = 48 * mm, 12 * mm
    jx = PAGE_W - MARGIN - jw
    jy = top_y - 13.5 * mm
    c.setLineWidth(0.5)
    c.setStrokeColor(BLACK)
    c.rect(jx, jy, jw, jh, stroke=1, fill=0)
    c.setFont("Helvetica", 6.5)
    c.setFillColor(GRAY_TEXT)
    c.drawCentredString(jx + jw / 2, jy + 7 * mm, "Subject to Jurisdiction")
    c.drawCentredString(jx + jw / 2, jy + 2.5 * mm, "in Delhi only")

    section_bottom = top_y - 23 * mm
    _hline(c, section_bottom)
    return section_bottom


def _draw_factory_section(
    c: pdfcanvas.Canvas,
    factory_name: str,
    factory_group: str,
    factory_unit: str,
    top_y: float,
) -> float:
    """Draw consignor/factory row. Returns y below separator."""
    lx = MARGIN + 3 * mm

    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(BLACK)
    c.drawString(lx, top_y - 7 * mm, f"M/s {factory_name}")

    c.setFont("Helvetica", 7.5)
    c.setFillColor(GRAY_TEXT)
    c.drawString(lx, top_y - 12 * mm, f"Group: {factory_group}   |   Unit: {factory_unit}")

    section_bottom = top_y - 17 * mm
    _hline(c, section_bottom)
    return section_bottom


def _draw_instructions(c: pdfcanvas.Canvas, top_y: float) -> float:
    """Draw delivery instructions row. Returns y below separator."""
    lx = MARGIN + 3 * mm
    c.setFont("Helvetica-Oblique", 7.5)
    c.setFillColor(GRAY_TEXT)
    instruction = (
        "Please deliver by truck at owner's risk, the goods mentioned below "
        "(duly insured). Goods should be in Dry and Fresh condition as contracted for."
    )
    c.drawString(lx, top_y - 6 * mm, instruction)

    section_bottom = top_y - 12 * mm
    _hline(c, section_bottom)
    return section_bottom


def _addr_paragraph(
    name: str,
    address: str,
    gst: str,
    district: str = "",
    state: str = "",
    pincode: str = "",
) -> Paragraph:
    """Build a multi-line address Paragraph for Bill To / Ship To cells."""
    parts: list[str] = [f"<b>{name}</b>"] if name else ["<b>—</b>"]
    if address:
        parts.append(address)
    loc = ", ".join(filter(None, [district, state]))
    if loc:
        parts.append(f"District: {loc}")
    if pincode:
        parts.append(f"Pin: {pincode}")
    if gst:
        parts.append(f"GSTIN: {gst}")
    style = ParagraphStyle(
        "addr",
        fontSize=7.5,
        fontName="Helvetica",
        leading=10.5,
        textColor=BLACK,
    )
    return Paragraph("<br/>".join(parts), style)


def _resolve_party(item: dict, order: dict, field: str) -> str:
    """Return item-level value if set, else fall back to order-level."""
    return item.get(field) or order.get(field, "")


def _group_items_by_party(items: list) -> list:
    """
    Group flat item list by bill_to_name.
    Returns an ordered list of party-group dicts, each with keys:
      bill_to_name, bill_to_address, bill_to_gst,
      ship_to_name, ship_to_address, ship_to_gst,
      items: [...]
    """
    groups: list = []
    seen: dict = {}  # bill_to_name key -> index in groups

    for item in items:
        key = (item.get("bill_to_name") or "").strip()
        if key not in seen:
            seen[key] = len(groups)
            groups.append({
                "bill_to_name": item.get("bill_to_name", ""),
                "bill_to_address": item.get("bill_to_address", ""),
                "bill_to_gst": item.get("bill_to_gst", ""),
                "ship_to_name": item.get("ship_to_name", ""),
                "ship_to_address": item.get("ship_to_address", ""),
                "ship_to_gst": item.get("ship_to_gst", ""),
                "items": [],
            })
        groups[seen[key]]["items"].append(item)

    return groups


def _build_main_table(order: dict, show_price: bool) -> Table:
    """
    Build the main table matching the reference DO template:
      4 party rows × 4 grade sub-rows = 16 sub-rows total.
    Bill To and Ship To columns span all 4 sub-rows of their party (merged cells).
    Sr. numbers are sequential 1–16 across all parties.
    """
    raw_items: list = order.get("items", [])

    # Group items by party
    groups = _group_items_by_party(raw_items)

    N_PARTIES = 4     # Fixed: 4 party slots (pre-printed template)
    N_SUBITEMS = 4    # Fixed: 4 grade sub-rows per party

    # Pad to always show all 4 party slots
    while len(groups) < N_PARTIES:
        groups.append({
            "bill_to_name": "", "bill_to_address": "", "bill_to_gst": "",
            "ship_to_name": "", "ship_to_address": "", "ship_to_gst": "",
            "items": [],
        })

    # Column widths
    bt_w = 52 * mm
    st_w = 52 * mm
    sr_w = 7 * mm
    item_rest = CONTENT_W - bt_w - st_w - sr_w

    if show_price:
        bgn_w = item_rest * 0.24
        grade_w = item_rest * 0.36
        qty_w = item_rest * 0.20
        rate_w = item_rest * 0.20
        col_widths = [bt_w, st_w, sr_w, bgn_w, grade_w, qty_w, rate_w]
        header_cells = ["-- Bill To --", "-- Ship To --", "Sr.", "BGN #", "Grade", "Qtls", "DO Rate"]
    else:
        grade_w = item_rest * 0.56
        qty_w = item_rest * 0.44
        col_widths = [bt_w, st_w, sr_w, grade_w, qty_w]
        header_cells = ["-- Bill To --", "-- Ship To --", "Sr.", "Grade", "Qtls"]

    header_row = [_para(h, bold=True, align=TA_CENTER) for h in header_cells]
    table_data = [header_row]

    span_commands: list = []
    global_sr = 1  # Sequential Sr# across all parties (1–16)

    for g_idx, group in enumerate(groups[:N_PARTIES]):
        group_items = list(group["items"][:N_SUBITEMS])
        # Pad to exactly N_SUBITEMS rows (blank rows = None)
        while len(group_items) < N_SUBITEMS:
            group_items.append(None)

        # Build party address paragraphs (first sub-row only; rest SPAN'd)
        bt_para = _addr_paragraph(
            group["bill_to_name"],
            group["bill_to_address"],
            group["bill_to_gst"],
        )
        # Per-party Ship To — each party's own address already contains full location.
        # Do NOT inject order-level district/state into per-party Ship To cells.
        st_para = _addr_paragraph(
            group["ship_to_name"],
            group["ship_to_address"],
            group["ship_to_gst"],
        )

        # Table row index (1-based, after header row at index 0)
        group_start_row = 1 + g_idx * N_SUBITEMS

        for s_idx, item in enumerate(group_items):
            # Only first sub-row carries the party cells; others are empty (SPANed)
            bt_cell = bt_para if s_idx == 0 else _para("")
            st_cell = st_para if s_idx == 0 else _para("")
            sr_cell = _para(str(global_sr), align=TA_CENTER)

            if item is not None:
                qty = item.get("quantity", 0)
                qty_str = f"{qty:.0f}" if qty == int(qty) else f"{qty:.2f}"
                if show_price:
                    price = item.get("price") or 0
                    row = [
                        bt_cell, st_cell, sr_cell,
                        _para(str(item.get("bgn_number", "") or ""), align=TA_CENTER),
                        _para(item.get("grade_name", "")),
                        _para(qty_str, align=TA_RIGHT),
                        _para(f"{price:,.2f}" if price else "", align=TA_RIGHT),
                    ]
                else:
                    row = [
                        bt_cell, st_cell, sr_cell,
                        _para(item.get("grade_name", "")),
                        _para(qty_str, align=TA_RIGHT),
                    ]
            else:
                # Blank pre-printed sub-row
                empty_count = 4 if show_price else 2
                row = [bt_cell, st_cell, sr_cell] + [_para("") for _ in range(empty_count)]

            table_data.append(row)
            global_sr += 1

        # SPAN Bill To and Ship To across all N_SUBITEMS sub-rows of this party
        group_end_row = group_start_row + N_SUBITEMS - 1
        span_commands.append(("SPAN", (0, group_start_row), (0, group_end_row)))
        span_commands.append(("SPAN", (1, group_start_row), (1, group_end_row)))

        # Thicker dividing line between party groups (not after the last group)
        if g_idx < N_PARTIES - 1:
            span_commands.append(("LINEBELOW", (0, group_end_row), (-1, group_end_row), 1.0, BLACK))

    tbl_style = [
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("BOX", (0, 0), (-1, -1), 0.6, BLACK),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BLACK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, BLACK),
        ("LINEAFTER", (1, 0), (1, -1), 0.8, BLACK),
        # Minimum row height per sub-row (~7mm)
        ("ROWHEIGHT", (0, 1), (-1, -1), 20),
    ] + span_commands

    tbl = Table(table_data, colWidths=col_widths)
    tbl.setStyle(TableStyle(tbl_style))
    return tbl


def _draw_totals_bar(
    c: pdfcanvas.Canvas,
    total_qty: float,
    top_y: float,
) -> float:
    """Draw GST note + total qty. Returns y below separator."""
    lx = MARGIN + 3 * mm
    qty_str = f"{total_qty:.0f}" if total_qty == int(total_qty) else f"{total_qty:.2f}"

    c.setFont("Helvetica", 7)
    c.setFillColor(GRAY_TEXT)
    c.drawString(lx, top_y - 5.5 * mm,
                 "^ Add: Goods and Services Tax, Insurance and other Applicable Govt. Levies")

    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(BLACK)
    c.drawRightString(PAGE_W - MARGIN - 3 * mm, top_y - 5.5 * mm, f"Total Qtls.: {qty_str}")

    section_bottom = top_y - 11 * mm
    _hline(c, section_bottom)
    return section_bottom


def _draw_footer(
    c: pdfcanvas.Canvas,
    date_str: str,
    truck_no: str,
    do_num: str,
    total_qty: float,
    co_name: str,
    top_y: float,
    bottom_y: float,
) -> None:
    """Draw footer: date/truck/DO fields on the left, signature block on the right."""
    qty_str = f"{total_qty:.0f}" if total_qty == int(total_qty) else f"{total_qty:.2f}"
    fields = [
        ("Date", date_str or "—"),
        ("Truck", truck_no or "Self Collection"),
        ("DO No.", do_num),
        ("Total Qtls.", qty_str),
    ]

    footer_h = top_y - bottom_y
    row_h = footer_h / 2.4
    col_offsets = [0, CONTENT_W * 0.32]

    for idx, (label, val) in enumerate(fields):
        col = idx % 2
        row = idx // 2
        fx = MARGIN + 3 * mm + col_offsets[col]
        fy = top_y - (row + 1) * row_h + 2 * mm

        c.setFont("Helvetica", 7)
        c.setFillColor(GRAY_TEXT)
        c.drawString(fx, fy + 4.5 * mm, f"{label}:")

        c.setFont("Helvetica-Bold", 8.5)
        c.setFillColor(BLACK)
        c.drawString(fx, fy, val)

    # Vertical divider before signature block
    div_x = MARGIN + CONTENT_W * 0.62
    c.setLineWidth(0.5)
    c.setStrokeColor(BLACK)
    c.line(div_x, top_y, div_x, bottom_y)

    # Signature block
    sig_w = PAGE_W - MARGIN - div_x
    sig_mid = div_x + sig_w / 2

    c.setFont("Helvetica", 8)
    c.setFillColor(GRAY_TEXT)
    c.drawCentredString(sig_mid, top_y - 7 * mm, "Yours Faithfully,")

    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(BLACK)
    c.drawCentredString(sig_mid, top_y - 13 * mm, f"For {co_name[:22]}")

    # Signature line
    sig_line_y = bottom_y + 9 * mm
    c.setLineWidth(0.5)
    c.line(div_x + 6 * mm, sig_line_y, PAGE_W - MARGIN - 6 * mm, sig_line_y)

    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(BLACK)
    c.drawCentredString(sig_mid, bottom_y + 3.5 * mm, "Authorised Signatory")


# ─── Main Entry Point ─────────────────────────────────────────────────────────

def generate_order_pdf(order: dict, company: dict, show_price: bool = True) -> bytes:
    """
    Generate a Delivery Order PDF matching the reference black-and-white template.

    Sections (top to bottom):
      1. Company header + jurisdiction notice
      2. Factory / consignor info
      3. Delivery instructions
      4. Main table: Bill To | Ship To | Sr | BGN# | Grade | Qtls | [Rate]
      5. GST footnote + total qty
      6. Footer: date/truck/DO fields + signature block
    """
    buf = io.BytesIO()
    c = pdfcanvas.Canvas(buf, pagesize=A4)

    # Watermark overlay
    wm_text = ""
    if order.get("status") == "CANCELLED":
        wm_text = "CANCELLED"
    elif order.get("revision_count", 0) > 0 or order.get("status") == "MODIFIED":
        wm_text = "MODIFIED"
    if wm_text:
        _watermark(c, wm_text)

    # Company fields
    co_name: str = company.get("name", "").upper()
    co_addr: str = company.get("address", "")
    co_gst: str = company.get("gst", "")
    co_phone: str = company.get("phone", "")

    # DO number + date
    do_num: str = order.get("do_number") or "DRAFT"
    fin_at: str = order.get("finalized_at") or order.get("created_at", "")
    date_str = ""
    if fin_at:
        try:
            dt = datetime.fromisoformat(fin_at.replace("Z", "+00:00"))
            date_str = dt.strftime("%d.%m.%Y")
        except Exception:
            date_str = fin_at[:10]

    factory_name: str = order.get("factory_name", "")
    factory_group: str = order.get("factory_group_code", "")
    factory_unit: str = order.get("factory_unit_code", "")
    truck_no: str = order.get("truck_no") or "Self Collection"
    items: list = order.get("items", [])
    total_qty: float = sum(item.get("quantity", 0) for item in items)

    # Outer border
    c.setLineWidth(1.0)
    c.setStrokeColor(BLACK)
    c.rect(MARGIN - 2 * mm, MARGIN - 2 * mm,
           CONTENT_W + 4 * mm, PAGE_H - 2 * MARGIN + 4 * mm, stroke=1, fill=0)

    # ── Draw sections top-down ─────────────────────────────────────────────
    y = PAGE_H - MARGIN
    y = _draw_header(c, co_name, co_addr, co_gst, co_phone, top_y=y)
    y = _draw_factory_section(c, factory_name, factory_group, factory_unit, top_y=y)
    y = _draw_instructions(c, top_y=y)

    # Reserve space for totals bar + footer at the bottom
    footer_h = 30 * mm
    totals_h = 13 * mm
    table_bottom_reserve = MARGIN + footer_h + totals_h

    # Build and place main table
    tbl = _build_main_table(order, show_price)
    available_h = y - table_bottom_reserve
    tbl_w, tbl_h = tbl.wrapOn(c, CONTENT_W, available_h)
    tbl_y = y - tbl_h
    tbl.drawOn(c, MARGIN, tbl_y)

    # Totals bar
    totals_y = _draw_totals_bar(c, total_qty, top_y=tbl_y)

    # Footer
    _draw_footer(
        c, date_str, truck_no, do_num, total_qty, co_name,
        top_y=totals_y, bottom_y=MARGIN,
    )

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.read()
