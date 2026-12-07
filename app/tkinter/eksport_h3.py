"""Map PNG and PDF analysis report exports for PSIP H3/BDOT10K.

PDF uses ReportLab and system TrueType fonts to support Polish diacritics.
"""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = (12, 22, 33)
PANEL = (20, 34, 49)
WHITE = (239, 247, 250)
MUTED = (158, 178, 196)
GREEN = (46, 215, 126)


# [NAUKA] Funkcja load_pil_font grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: size, bold.
# Ważne wywołania w tym bloku: ImageFont.load_default, Path(p).is_file, ImageFont.truetype, Path.
def load_pil_font(size, bold=False):
    paths = ([r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
             if bold else [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf"])
    paths += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
              else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for p in paths:
        if Path(p).is_file():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# [NAUKA] Funkcja fmt_num grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value, decimals.
# Ważne wywołania w tym bloku: float, n.is_integer, f'{n:,.{decimals}f}'.replace(',', ' ').replace, math.isfinite, f'{int(n):,}'.replace.
def fmt_num(value, decimals=2):
    if value is None:
        return "—"
    try:
        n = float(value)
        if not math.isfinite(n):
            return "—"
        if n.is_integer():
            return f"{int(n):,}".replace(",", " ")
        return f"{n:,.{decimals}f}".replace(",", " ").replace(".", ",")
    except (TypeError, ValueError):
        return str(value)


# [NAUKA] Funkcja get_summary grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: values.
# Ważne wywołania w tym bloku: float, len, sum, min, max.
def get_summary(values):
    numbers = [float(v) for v in values.values() if v is not None and math.isfinite(float(v))]
    if not numbers:
        return {"count": 0, "positive": 0, "total": 0, "mean": 0, "min": 0, "max": 0}
    return {"count": len(numbers), "positive": sum(v > 0 for v in numbers),
            "total": sum(numbers), "mean": sum(numbers) / len(numbers),
            "min": min(numbers), "max": max(numbers)}


# [NAUKA] Funkcja _nice_scale grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: scale.
# Ważne wywołania w tym bloku: math.floor, min, math.log10, max, abs.
def _nice_scale(scale):
    # Wanted about 170 output pixels; select nice round distance in ground meters.
    target = 170 / scale
    exponent = math.floor(math.log10(max(1e-6, target)))
    candidates = [m * 10 ** e for e in (exponent - 1, exponent, exponent + 1)
                  for m in (1, 2, 5)]
    distance = min(candidates, key=lambda d: abs(d - target))
    return distance, distance * scale


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację prepare_export_image.
# Wejście: draw_fn, ds, metric, level, center, scale, canvas_size, osm, show_osm, opacity, metric_title, metric_units, selected_id, bdot_features.
# Ważne wywołania w tym bloku: draw_fn, Image.new, output.paste, ImageDraw.Draw, load_pil_font.
def prepare_export_image(draw_fn, ds, metric, level, center, scale, canvas_size,
                         osm, show_osm, opacity, metric_title, metric_units,
                         selected_id=None, bdot_features=()):
    """Hi-res map of *current view*. Does not request extra OSM tiles."""
    w0, h0 = canvas_size
    factor = 2
    width, height = max(w0, 500) * factor, max(h0, 350) * factor
    actual_scale = scale * factor
    map_img, _, maxval = draw_fn(ds, metric, center, actual_scale,
                                 (width, height), osm=osm, show_osm=show_osm,
                                 overlay_alpha=opacity, request_tiles=False,
                                 tile_zoom=osm.zoom_for_scale(scale) if show_osm else None,
                                 bdot_features=bdot_features)
    header, footer = 146, 150
    output = Image.new("RGB", (width, header + height + footer), BG)
    output.paste(map_img, (0, header))
    draw = ImageDraw.Draw(output)
    main_font = load_pil_font(49, bold=True)
    sub_font = load_pil_font(27)
    tiny_font = load_pil_font(22)
    draw.text((45, 27), "PSIP / H3 + BDOT10K", font=main_font, fill=WHITE)
    draw.text((45, 91), f"Powiat miński  •  {level}  •  EPSG:3857", font=sub_font, fill=MUTED)
    # footer data labels and fixed visible OSM attribution if tiles are enabled
    draw.rectangle((0, header + height, width, output.height), fill=PANEL)
    short = metric_title if len(metric_title) <= 60 else metric_title[:57] + "..."
    draw.text((45, header + height + 20), short, font=sub_font, fill=WHITE)
    draw.text((45, header + height + 70),
              f"Zakres: {'-1 – +1 (stały IOP)' if metric == 'iop_offroad' else '0 – ' + fmt_num(maxval)} {metric_units}  |  Heksagony: {len(ds.features):,}".replace(",", " "),
              font=tiny_font, fill=MUTED)
    latitude = math.degrees(2*math.atan(math.exp(center[1]/6378137))-math.pi/2)
    distance, px_len = _nice_scale(actual_scale/max(.01,math.cos(math.radians(latitude))))
    right = width - 45
    y = header + height + 65
    draw.line([(right - px_len, y), (right, y)], width=5, fill=GREEN)
    draw.line([(right - px_len, y - 7), (right - px_len, y + 7)], width=4, fill=GREEN)
    draw.line([(right, y - 7), (right, y + 7)], width=4, fill=GREEN)
    draw.text((right, y + 12), f"≈ {fmt_num(distance)} m w terenie", anchor="ra",
              font=tiny_font, fill=MUTED)
    draw.text((45, output.height - 32), datetime.now().strftime("Data: %d.%m.%Y  %H:%M"),
              font=tiny_font, fill=MUTED)
    if show_osm:
        txt = getattr(osm, "attribution", "© OpenStreetMap contributors")
        text_box = draw.textbbox((0, 0), txt, font=tiny_font)
        boxw = text_box[2] + 26
        boxh = text_box[3] - text_box[1] + 18
        bx, by = width - boxw - 17, header + height - boxh - 17
        draw.rectangle((bx, by, bx + boxw, by + boxh), fill=(255, 255, 255))
        draw.text((bx + 13, by + 6), txt, font=tiny_font, fill=(30, 45, 50))
    return output


# [NAUKA] Funkcja _register_fonts grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Ważne wywołania w tym bloku: pdfmetrics.getFont, Path(reg).exists, Path(bold).exists, pdfmetrics.registerFont, TTFont.
def _register_fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    try:
        pdfmetrics.getFont("PSIP-Regular")
        return "PSIP-Regular", "PSIP-Bold"
    except KeyError:
        pass
    candidates = [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for reg, bold in candidates:
        if Path(reg).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("PSIP-Regular", reg))
            pdfmetrics.registerFont(TTFont("PSIP-Bold", bold))
            return "PSIP-Regular", "PSIP-Bold"
    return "Helvetica", "Helvetica-Bold"


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację export_pdf.
# Wejście: path, map_image, level, table, metric, metric_title, units, metric_values, metric_totals, all_metric_names, selected_id, osm_enabled, connection_label, attribution.
# Ważne wywołania w tym bloku: _register_fonts, colors.HexColor, ParagraphStyle, SimpleDocTemplate, BytesIO.
def export_pdf(path, map_image, level, table, metric, metric_title, units,
               metric_values, metric_totals, all_metric_names, selected_id=None,
               osm_enabled=True, connection_label="localhost:5444 / psip", attribution="© OpenStreetMap contributors"):
    """PDF: overview, thematic statistics, top 10, 64-layer aggregate totals."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.units import mm
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image as RLImage,
                                    Table, TableStyle, PageBreak, KeepTogether)

    regular, bold = _register_fonts()
    dark = colors.HexColor("#142231")
    green = colors.HexColor("#179a65")
    pale = colors.HexColor("#edf5f1")
    dim = colors.HexColor("#627384")
    body = ParagraphStyle("PSIPBody", fontName=regular, fontSize=9, leading=14,
                          textColor=dark, spaceAfter=5)
    h1 = ParagraphStyle("PSIPH1", parent=body, fontName=bold, fontSize=19, leading=23, spaceAfter=7)
    h2 = ParagraphStyle("PSIPH2", parent=body, fontName=bold, fontSize=12, leading=16,
                        spaceBefore=12, spaceAfter=6)
    small = ParagraphStyle("PSIPSmall", parent=body, fontSize=8, leading=12)
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=17*mm,
                            rightMargin=17*mm, topMargin=14*mm, bottomMargin=13*mm,
                            title=f"PSIP BDOT10K {level} - raport agregacji",
                            author="PSIP / H3 + BDOT10K")
    avail_w = doc.width

    story = [Paragraph("RAPORT ANALIZY H3 / BDOT10K", h1),
             Paragraph(f"Powiat miński • {level} • <b>{table}</b> • geometrie EPSG:3857", body),
             Paragraph(f"Analizowana cecha: <b>{metric_title}</b> ({metric})", body),
             Paragraph(f"Data opracowania: {datetime.now():%d.%m.%Y %H:%M}  |  PostGIS: {connection_label}", small)]
    mem = BytesIO()
    map_image.save(mem, format="PNG", optimize=False)
    mem.seek(0)
    image_ratio = map_image.height / map_image.width
    map_w = min(avail_w, 715)
    map_h = map_w * image_ratio
    map_h = min(map_h, 320)
    map_w = map_h / image_ratio
    story.append(RLImage(mem, width=map_w, height=map_h))
    summary = get_summary(metric_values)
    blocks = [
        ("Heksagony", fmt_num(summary["count"])),
        ("Z wartością > 0", fmt_num(summary["positive"])),
        ("Minimum", f"{fmt_num(summary['min'])} {units}"),
        ("Średnia", f"{fmt_num(summary['mean'])} {units}"),
        ("Maksimum", f"{fmt_num(summary['max'])} {units}"),
    ]
    tbl = Table([[Paragraph(t, small) for t, _ in blocks],
                 [Paragraph(f"<b>{v}</b>", body) for _, v in blocks]],
                colWidths=[avail_w/5]*5)
    tbl.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,-1), pale),
                             ("LINEBELOW",(0,-1),(-1,-1),.7, green),
                             ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                             ("TOPPADDING",(0,0),(-1,-1),7),
                             ("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story += [Spacer(1, 8), tbl, Spacer(1, 6),
              Paragraph("Powierzchnie i długości obliczono metrycznie w EPSG:2180; geometrie w bazie zapisano w EPSG:3857.", small)]
    if metric == "iop_offroad":
        story.append(Paragraph("IOP jest wskaźnikiem scenariuszowym, nie procentem przejezdności. Czerwony: ograniczenia; biały: neutralny; zielony: korzystniejsze warunki. Drogi i bariery są oddzielnymi wskaźnikami.", small))
    story.append(PageBreak())
    story.append(Paragraph("NAJWYŻSZE WARTOŚCI W HEKSAGONACH", h1))
    story.append(Paragraph(f"Atrybut: {metric_title}", body))
    top = sorted(metric_values.items(), key=lambda item: item[1], reverse=True)[:15]
    data = [["Nr", "Identyfikator H3", f"Wartość [{units}]"]]
    data.extend([[str(i), hid, fmt_num(v)] for i, (hid, v) in enumerate(top, 1)])
    story.append(_make_table(data, [42, 270, 174], regular, bold))
    if selected_id:
        story.extend([Spacer(1, 10), Paragraph(f"Heksagon wskazany na mapie: <b>{selected_id}</b>", body)])
    story.extend([Spacer(1, 12), Paragraph("AGREGACJE WSZYSTKICH KLAS BDOT10K", h2),
                  Paragraph("Suma każdego atrybutu po heksagonach bieżącej siatki. Wartości punktowe na granicach heksagonów mogą zostać przypisane do więcej niż jednej komórki.", small)])
    from bdot_names import metric_label
    rows = [["Lp.", "Atrybut BDOT10K", "Suma", "Jednostka"]]
    for i, col in enumerate(all_metric_names, 1):
        unit = "m²" if col.startswith("area_") else "m" if col.startswith("length_") else "szt."
        rows.append([str(i), Paragraph(metric_label(col), small), fmt_num(metric_totals.get(col, 0)), unit])
    # Split table automatically over as many pages as needed.
    story.append(_make_table(rows, [33, 310, 113, 64], regular, bold))

    # [NAUKA] Funkcja footer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: c, d.
    # Ważne wywołania w tym bloku: c.setFont, c.setFillColor, c.drawString, c.drawRightString, landscape.
    def footer(c, d):
        c.setFont(regular, 8)
        c.setFillColor(dim)
        c.drawString(17*mm, 9*mm, "PSIP • H3 / BDOT10K • Powiat miński • EPSG:3857")
        c.drawRightString(landscape(A4)[0] - 17*mm, 9*mm, f"Strona {d.page}")
        if osm_enabled:
            c.drawRightString(landscape(A4)[0] - 17*mm, 13*mm, attribution)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# [NAUKA] Funkcja _make_table grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: rows, widths, font, bold_font.
# Ważne wywołania w tym bloku: Table, t.setStyle, TableStyle, colors.HexColor.
def _make_table(rows, widths, font, bold_font):
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle
    t = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0), colors.HexColor("#294154")),
        ("TEXTCOLOR",(0,0),(-1,0), colors.white),
        ("FONTNAME",(0,0),(-1,0),bold_font),
        ("FONTNAME",(0,1),(-1,-1),font),
        ("FONTSIZE",(0,0),(-1,-1),8),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#eff5f7")]),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("TOPPADDING",(0,0),(-1,-1),6),
        ("BOTTOMPADDING",(0,0),(-1,-1),6),
        ("LINEBELOW",(0,-1),(-1,-1),.4,colors.HexColor("#c6d1d9")),
    ]))
    return t
