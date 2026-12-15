"""Map PNG and PDF analysis report exports for PSIP H3/BDOT10K.

PDF uses ReportLab and system TrueType fonts to support Polish diacritics.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.

from datetime import datetime
# Udostępnia datetime z modułu datetime.
from io import BytesIO
# Udostępnia BytesIO z modułu io.
import math
# Udostępnia math.
from pathlib import Path
# Udostępnia Path z modułu pathlib.

from PIL import Image, ImageDraw, ImageFont
# Udostępnia Image, ImageDraw, ImageFont z modułu PIL.

BG = (12, 22, 33)
# Tworzy krotkę dla BG.
PANEL = (20, 34, 49)
# Tworzy krotkę dla PANEL.
WHITE = (239, 247, 250)
# Tworzy krotkę dla WHITE.
MUTED = (158, 178, 196)
# Tworzy krotkę dla MUTED.
GREEN = (46, 215, 126)
# Tworzy krotkę dla GREEN.


# [NAUKA] Funkcja load_pil_font grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: size, bold.
# Ważne wywołania w tym bloku: ImageFont.load_default, Path(p).is_file, ImageFont.truetype, Path.
def load_pil_font(size, bold=False):
# Definiuje funkcję load_pil_font. Ciało wykona się przy wywołaniu.
    paths = ([r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
    # Zapisuje wynik w paths. Wybiera pierwszą wartość, gdy zachodzi bold, w przeciwnym razie drugą.
             if bold else [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf"])
             # Kolejna część danych lub definicji używanej w load_pil_font.
    paths += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
    # Aktualizuje paths z użyciem poprzedniej wartości i ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype.
              else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
              # Dalsza część wyrażenia lub tekstu w load_pil_font.
    for p in paths:
    # Pobiera kolejno elementy z paths i podstawia pod p.
        if Path(p).is_file():
        # Wykonuje blok, gdy Path(p).is_file().
            return ImageFont.truetype(p, size)
            # Kończy funkcję i zwraca ImageFont.truetype(p, size). Wywołuje ImageFont.truetype z podanymi argumentami.
    return ImageFont.load_default()
    # Kończy funkcję i zwraca ImageFont.load_default(). Wywołuje ImageFont.load_default z podanymi argumentami.


# [NAUKA] Funkcja fmt_num grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value, decimals.
# Ważne wywołania w tym bloku: float, n.is_integer, f'{n:,.{decimals}f}'.replace(',', ' ').replace, math.isfinite, f'{int(n):,}'.replace.
def fmt_num(value, decimals=2):
# Definiuje funkcję fmt_num. Ciało wykona się przy wywołaniu.
    if value is None:
    # Wykonuje blok, gdy value is None.
        return "—"
        # Kończy funkcję i zwraca '—'.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        n = float(value)
        # Zapisuje wynik w n. Zamienia wartość na liczbę zmiennoprzecinkową.
        if not math.isfinite(n):
        # Wchodzi do bloku, jeśli math.isfinite(n) jest fałszywe lub puste.
            return "—"
            # Kończy funkcję i zwraca '—'.
        if n.is_integer():
        # Wykonuje blok, gdy n.is_integer().
            return f"{int(n):,}".replace(",", " ")
            # Kończy funkcję i zwraca f'{int(n):,}'.replace(',', ' '). Wywołuje f'{int(n):,}'.replace z podanymi argumentami.
        return f"{n:,.{decimals}f}".replace(",", " ").replace(".", ",")
        # Kończy funkcję i zwraca f'{n:,.{decimals}f}'.replace(',', ' ').replace('.', ','). Wywołuje f'{n:,.{decimals}f}'.replace(',', ' ').replace z podanymi argumentami.
    except (TypeError, ValueError):
    # Obsługuje wyjątek (TypeError, ValueError).
        return str(value)
        # Kończy funkcję i zwraca str(value). Wywołuje str z podanymi argumentami.


# [NAUKA] Funkcja get_summary grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: values.
# Ważne wywołania w tym bloku: float, len, sum, min, max.
def get_summary(values):
# Definiuje funkcję get_summary. Ciało wykona się przy wywołaniu.
    numbers = [float(v) for v in values.values() if v is not None and math.isfinite(float(v))]
    # Zapisuje wynik w numbers. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    if not numbers:
    # Wchodzi do bloku, jeśli numbers jest fałszywe lub puste.
        return {"count": 0, "positive": 0, "total": 0, "mean": 0, "min": 0, "max": 0}
        # Kończy funkcję i zwraca {'count': 0, 'positive': 0, 'total': 0, 'mean': 0, 'min': 0, 'max': 0}.
    return {"count": len(numbers), "positive": sum(v > 0 for v in numbers),
    # Kończy funkcję i zwraca {'count': len(numbers), 'positive': sum((v > 0 for v in numbers)), 'total': sum(numbers), 'mean.
            "total": sum(numbers), "mean": sum(numbers) / len(numbers),
            # Kolejna część danych lub definicji używanej w get_summary.
            "min": min(numbers), "max": max(numbers)}
            # Kolejna część danych lub definicji używanej w get_summary.


# [NAUKA] Funkcja _nice_scale grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: scale.
# Ważne wywołania w tym bloku: math.floor, min, math.log10, max, abs.
def _nice_scale(scale):
# Definiuje funkcję _nice_scale. Ciało wykona się przy wywołaniu.
    # Wanted about 170 output pixels; select nice round distance in ground meters.
    target = 170 / scale
    # Zapisuje wynik w target. Oblicza 170 / scale.
    exponent = math.floor(math.log10(max(1e-6, target)))
    # Zapisuje wynik w exponent. Wywołuje math.floor z podanymi argumentami.
    candidates = [m * 10 ** e for e in (exponent - 1, exponent, exponent + 1)
    # Zapisuje wynik w candidates. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                  for m in (1, 2, 5)]
                  # Dalsza część wyrażenia lub tekstu w _nice_scale.
    distance = min(candidates, key=lambda d: abs(d - target))
    # Zapisuje wynik w distance. Wybiera najmniejszą wartość.
    return distance, distance * scale
    # Kończy funkcję i zwraca (distance, distance * scale).


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację prepare_export_image.
# Wejście: draw_fn, ds, metric, level, center, scale, canvas_size, osm, show_osm, opacity, metric_title, metric_units, selected_id, bdot_features.
# Ważne wywołania w tym bloku: draw_fn, Image.new, output.paste, ImageDraw.Draw, load_pil_font.
def prepare_export_image(draw_fn, ds, metric, level, center, scale, canvas_size,
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację prepare_export_image.
                         osm, show_osm, opacity, metric_title, metric_units,
                         # Dalsza część wyrażenia lub tekstu w prepare_export_image.
                         selected_id=None, bdot_features=()):
                         # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. selected_id.
    """Hi-res map of *current view*. Does not request extra OSM tiles."""
    # Tekst dokumentacji.
    w0, h0 = canvas_size
    # Zapisuje wynik w (w0, h0).
    factor = 2
    # Ustawia factor na 2.
    width, height = max(w0, 500) * factor, max(h0, 350) * factor
    # Tworzy krotkę dla (width, height).
    actual_scale = scale * factor
    # Zapisuje wynik w actual_scale. Oblicza scale * factor.
    map_img, _, maxval = draw_fn(ds, metric, center, actual_scale,
    # Zapisuje wynik w (map_img, _, maxval). Wywołuje draw_fn z podanymi argumentami.
                                 (width, height), osm=osm, show_osm=show_osm,
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. (width, height), osm.
                                 overlay_alpha=opacity, request_tiles=False,
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. overlay_alpha.
                                 tile_zoom=osm.zoom_for_scale(scale) if show_osm else None,
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. tile_zoom.
                                 bdot_features=bdot_features)
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bdot_features.
    header, footer = 146, 150
    # Tworzy krotkę dla (header, footer).
    output = Image.new("RGB", (width, header + height + footer), BG)
    # Zapisuje wynik w output. Wywołuje Image.new z podanymi argumentami.
    output.paste(map_img, (0, header))
    # Wywołuje output.paste z podanymi argumentami.
    draw = ImageDraw.Draw(output)
    # Zapisuje wynik w draw. Wywołuje ImageDraw.Draw z podanymi argumentami.
    main_font = load_pil_font(49, bold=True)
    # Zapisuje wynik w main_font. Wywołuje load_pil_font z podanymi argumentami.
    sub_font = load_pil_font(27)
    # Zapisuje wynik w sub_font. Wywołuje load_pil_font z podanymi argumentami.
    tiny_font = load_pil_font(22)
    # Zapisuje wynik w tiny_font. Wywołuje load_pil_font z podanymi argumentami.
    draw.text((45, 27), "PSIP / H3 + BDOT10K", font=main_font, fill=WHITE)
    # Wywołuje draw.text z podanymi argumentami.
    draw.text((45, 91), f"Powiat miński  •  {level}  •  EPSG:3857", font=sub_font, fill=MUTED)
    # Wywołuje draw.text z podanymi argumentami.
    # footer data labels and fixed visible OSM attribution if tiles are enabled
    draw.rectangle((0, header + height, width, output.height), fill=PANEL)
    # Wywołuje draw.rectangle z podanymi argumentami.
    short = metric_title if len(metric_title) <= 60 else metric_title[:57] + "..."
    # Zapisuje wynik w short. Wybiera pierwszą wartość, gdy zachodzi len(metric_title) <= 60, w przeciwnym razie drugą.
    draw.text((45, header + height + 20), short, font=sub_font, fill=WHITE)
    # Wywołuje draw.text z podanymi argumentami.
    draw.text((45, header + height + 70),
    # Wywołuje draw.text z podanymi argumentami.
              f"Zakres: {'-1 – +1 (stały IOP)' if metric == 'iop_offroad' else '0 – ' + fmt_num(maxval)} {metric_units}  |  Heksagony: {len(ds.features):,}".replace(",", " "),
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. f"Zakres: {'-1 – +1 (stały IOP)' if metr.
              font=tiny_font, fill=MUTED)
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
    latitude = math.degrees(2*math.atan(math.exp(center[1]/6378137))-math.pi/2)
    # Zapisuje wynik w latitude. Wywołuje math.degrees z podanymi argumentami.
    distance, px_len = _nice_scale(actual_scale/max(.01,math.cos(math.radians(latitude))))
    # Zapisuje wynik w (distance, px_len). Wywołuje _nice_scale z podanymi argumentami.
    right = width - 45
    # Zapisuje wynik w right. Oblicza width - 45.
    y = header + height + 65
    # Zapisuje wynik w y. Oblicza header + height + 65.
    draw.line([(right - px_len, y), (right, y)], width=5, fill=GREEN)
    # Wywołuje draw.line z podanymi argumentami.
    draw.line([(right - px_len, y - 7), (right - px_len, y + 7)], width=4, fill=GREEN)
    # Wywołuje draw.line z podanymi argumentami.
    draw.line([(right, y - 7), (right, y + 7)], width=4, fill=GREEN)
    # Wywołuje draw.line z podanymi argumentami.
    draw.text((right, y + 12), f"≈ {fmt_num(distance)} m w terenie", anchor="ra",
    # Wywołuje draw.text z podanymi argumentami.
              font=tiny_font, fill=MUTED)
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
    draw.text((45, output.height - 32), datetime.now().strftime("Data: %d.%m.%Y  %H:%M"),
    # Wywołuje draw.text z podanymi argumentami.
              font=tiny_font, fill=MUTED)
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
    if show_osm:
    # Wykonuje blok, gdy show_osm.
        txt = getattr(osm, "attribution", "© OpenStreetMap contributors")
        # Zapisuje wynik w txt. Wywołuje getattr z podanymi argumentami.
        text_box = draw.textbbox((0, 0), txt, font=tiny_font)
        # Zapisuje wynik w text_box. Wywołuje draw.textbbox z podanymi argumentami.
        boxw = text_box[2] + 26
        # Zapisuje wynik w boxw. Oblicza text_box[2] + 26.
        boxh = text_box[3] - text_box[1] + 18
        # Zapisuje wynik w boxh. Oblicza text_box[3] - text_box[1] + 18.
        bx, by = width - boxw - 17, header + height - boxh - 17
        # Tworzy krotkę dla (bx, by).
        draw.rectangle((bx, by, bx + boxw, by + boxh), fill=(255, 255, 255))
        # Wywołuje draw.rectangle z podanymi argumentami.
        draw.text((bx + 13, by + 6), txt, font=tiny_font, fill=(30, 45, 50))
        # Wywołuje draw.text z podanymi argumentami.
    return output
    # Kończy funkcję i zwraca output.


# [NAUKA] Funkcja _register_fonts grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Ważne wywołania w tym bloku: pdfmetrics.getFont, Path(reg).exists, Path(bold).exists, pdfmetrics.registerFont, TTFont.
def _register_fonts():
# Definiuje funkcję _register_fonts. Ciało wykona się przy wywołaniu.
    from reportlab.pdfbase import pdfmetrics
    # Udostępnia pdfmetrics z modułu reportlab.pdfbase.
    from reportlab.pdfbase.ttfonts import TTFont
    # Udostępnia TTFont z modułu reportlab.pdfbase.ttfonts.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        pdfmetrics.getFont("PSIP-Regular")
        # Wywołuje pdfmetrics.getFont z podanymi argumentami.
        return "PSIP-Regular", "PSIP-Bold"
        # Kończy funkcję i zwraca ('PSIP-Regular', 'PSIP-Bold').
    except KeyError:
    # Obsługuje wyjątek KeyError.
        pass
        # Nie wykonuje żadnej czynności.
    candidates = [
    # Tworzy listę dla candidates.
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        # Kolejna część danych lub definicji używanej w _register_fonts.
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        # Kolejna część danych lub definicji używanej w _register_fonts.
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        # Dalsza część wyrażenia lub tekstu w _register_fonts.
    ]
    # Domyka listę.
    for reg, bold in candidates:
    # Pobiera kolejno elementy z candidates i podstawia pod (reg, bold).
        if Path(reg).exists() and Path(bold).exists():
        # Wykonuje blok, gdy Path(reg).exists() and Path(bold).exists().
            pdfmetrics.registerFont(TTFont("PSIP-Regular", reg))
            # Wywołuje pdfmetrics.registerFont z podanymi argumentami.
            pdfmetrics.registerFont(TTFont("PSIP-Bold", bold))
            # Wywołuje pdfmetrics.registerFont z podanymi argumentami.
            return "PSIP-Regular", "PSIP-Bold"
            # Kończy funkcję i zwraca ('PSIP-Regular', 'PSIP-Bold').
    return "Helvetica", "Helvetica-Bold"
    # Kończy funkcję i zwraca ('Helvetica', 'Helvetica-Bold').


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację export_pdf.
# Wejście: path, map_image, level, table, metric, metric_title, units, metric_values, metric_totals, all_metric_names, selected_id, osm_enabled, connection_label, attribution.
# Ważne wywołania w tym bloku: _register_fonts, colors.HexColor, ParagraphStyle, SimpleDocTemplate, BytesIO.
def export_pdf(path, map_image, level, table, metric, metric_title, units,
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację export_pdf.
               metric_values, metric_totals, all_metric_names, selected_id=None,
               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. metric_values, metric_totals, all_metric.
               osm_enabled=True, connection_label="localhost:5444 / psip", attribution="© OpenStreetMap contributors"):
               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. osm_enabled.
    """PDF: overview, thematic statistics, top 10, 64-layer aggregate totals."""
    # Tekst dokumentacji.
    from reportlab.lib import colors
    # Udostępnia colors z modułu reportlab.lib.
    from reportlab.lib.pagesizes import A4, landscape
    # Udostępnia A4, landscape z modułu reportlab.lib.pagesizes.
    from reportlab.lib.styles import ParagraphStyle
    # Udostępnia ParagraphStyle z modułu reportlab.lib.styles.
    from reportlab.lib.enums import TA_CENTER
    # Udostępnia TA_CENTER z modułu reportlab.lib.enums.
    from reportlab.lib.units import mm
    # Udostępnia mm z modułu reportlab.lib.units.
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image as RLImage,
    # Udostępnia SimpleDocTemplate, Paragraph, Spacer, Image jako RLImage, Table, TableStyle, PageBreak, KeepTogether z modułu reportlab.platypus.
                                    Table, TableStyle, PageBreak, KeepTogether)
                                    # Dalsza część wyrażenia lub tekstu w export_pdf.

    regular, bold = _register_fonts()
    # Zapisuje wynik w (regular, bold). Wywołuje _register_fonts z podanymi argumentami.
    dark = colors.HexColor("#142231")
    # Zapisuje wynik w dark. Wywołuje colors.HexColor z podanymi argumentami.
    green = colors.HexColor("#179a65")
    # Zapisuje wynik w green. Wywołuje colors.HexColor z podanymi argumentami.
    pale = colors.HexColor("#edf5f1")
    # Zapisuje wynik w pale. Wywołuje colors.HexColor z podanymi argumentami.
    dim = colors.HexColor("#627384")
    # Zapisuje wynik w dim. Wywołuje colors.HexColor z podanymi argumentami.
    body = ParagraphStyle("PSIPBody", fontName=regular, fontSize=9, leading=14,
    # Zapisuje wynik w body. Wywołuje ParagraphStyle z podanymi argumentami.
                          textColor=dark, spaceAfter=5)
                          # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. textColor.
    h1 = ParagraphStyle("PSIPH1", parent=body, fontName=bold, fontSize=19, leading=23, spaceAfter=7)
    # Zapisuje wynik w h1. Wywołuje ParagraphStyle z podanymi argumentami.
    h2 = ParagraphStyle("PSIPH2", parent=body, fontName=bold, fontSize=12, leading=16,
    # Zapisuje wynik w h2. Wywołuje ParagraphStyle z podanymi argumentami.
                        spaceBefore=12, spaceAfter=6)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. spaceBefore.
    small = ParagraphStyle("PSIPSmall", parent=body, fontSize=8, leading=12)
    # Zapisuje wynik w small. Wywołuje ParagraphStyle z podanymi argumentami.
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=17*mm,
    # Zapisuje wynik w doc. Wywołuje SimpleDocTemplate z podanymi argumentami.
                            rightMargin=17*mm, topMargin=14*mm, bottomMargin=13*mm,
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. rightMargin.
                            title=f"PSIP BDOT10K {level} - raport agregacji",
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. title.
                            author="PSIP / H3 + BDOT10K")
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. author.
    avail_w = doc.width
    # Zapisuje wynik w avail_w.

    story = [Paragraph("RAPORT ANALIZY H3 / BDOT10K", h1),
    # Tworzy listę dla story.
             Paragraph(f"Powiat miński • {level} • <b>{table}</b> • geometrie EPSG:3857", body),
             # Kolejna część danych lub definicji używanej w export_pdf.
             Paragraph(f"Analizowana cecha: <b>{metric_title}</b> ({metric})", body),
             # Kolejna część danych lub definicji używanej w export_pdf.
             Paragraph(f"Data opracowania: {datetime.now():%d.%m.%Y %H:%M}  |  PostGIS: {connection_label}", small)]
             # Kolejna część danych lub definicji używanej w export_pdf.
    mem = BytesIO()
    # Zapisuje wynik w mem. Wywołuje BytesIO z podanymi argumentami.
    map_image.save(mem, format="PNG", optimize=False)
    # Wywołuje map_image.save z podanymi argumentami.
    mem.seek(0)
    # Wywołuje mem.seek z podanymi argumentami.
    image_ratio = map_image.height / map_image.width
    # Zapisuje wynik w image_ratio. Oblicza map_image.height / map_image.width.
    map_w = min(avail_w, 715)
    # Zapisuje wynik w map_w. Wybiera najmniejszą wartość.
    map_h = map_w * image_ratio
    # Zapisuje wynik w map_h. Oblicza map_w * image_ratio.
    map_h = min(map_h, 320)
    # Zapisuje wynik w map_h. Wybiera najmniejszą wartość.
    map_w = map_h / image_ratio
    # Zapisuje wynik w map_w. Oblicza map_h / image_ratio.
    story.append(RLImage(mem, width=map_w, height=map_h))
    # Dopisuje element na końcu listy.
    summary = get_summary(metric_values)
    # Zapisuje wynik w summary. Wywołuje get_summary z podanymi argumentami.
    blocks = [
    # Tworzy listę dla blocks.
        ("Heksagony", fmt_num(summary["count"])),
        # Dalsza część wyrażenia lub tekstu w export_pdf.
        ("Z wartością > 0", fmt_num(summary["positive"])),
        # Dalsza część wyrażenia lub tekstu w export_pdf.
        ("Minimum", f"{fmt_num(summary['min'])} {units}"),
        # Dalsza część wyrażenia lub tekstu w export_pdf.
        ("Średnia", f"{fmt_num(summary['mean'])} {units}"),
        # Dalsza część wyrażenia lub tekstu w export_pdf.
        ("Maksimum", f"{fmt_num(summary['max'])} {units}"),
        # Dalsza część wyrażenia lub tekstu w export_pdf.
    ]
    # Domyka listę.
    tbl = Table([[Paragraph(t, small) for t, _ in blocks],
    # Zapisuje wynik w tbl. Wywołuje Table z podanymi argumentami.
                 [Paragraph(f"<b>{v}</b>", body) for _, v in blocks]],
                 # Dalsza część wyrażenia lub tekstu w export_pdf.
                colWidths=[avail_w/5]*5)
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. colWidths.
    tbl.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,-1), pale),
    # Wywołuje tbl.setStyle z podanymi argumentami.
                             ("LINEBELOW",(0,-1),(-1,-1),.7, green),
                             # Dalsza część wyrażenia lub tekstu w export_pdf.
                             ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                             # Dalsza część wyrażenia lub tekstu w export_pdf.
                             ("TOPPADDING",(0,0),(-1,-1),7),
                             # Dalsza część wyrażenia lub tekstu w export_pdf.
                             ("BOTTOMPADDING",(0,0),(-1,-1),7)]))
                             # Dalsza część wyrażenia lub tekstu w export_pdf.
    story += [Spacer(1, 8), tbl, Spacer(1, 6),
    # Aktualizuje story z użyciem poprzedniej wartości i [Spacer(1, 8), tbl, Spacer(1, 6), Paragraph('Powierzchnie i długości obliczono metrycznie w EPS.
              Paragraph("Powierzchnie i długości obliczono metrycznie w EPSG:2180; geometrie w bazie zapisano w EPSG:3857.", small)]
              # Kolejna część danych lub definicji używanej w export_pdf.
    if metric == "iop_offroad":
    # Wykonuje blok, gdy metric == 'iop_offroad'.
        story.append(Paragraph("IOP jest wskaźnikiem scenariuszowym, nie procentem przejezdności. Czerwony: ograniczenia; biały: neutralny; zielony: korzystniejsze warunki. Drogi i bariery są oddzielnymi wskaźnikami.", small))
        # Dopisuje element na końcu listy.
    story.append(PageBreak())
    # Dopisuje element na końcu listy.
    story.append(Paragraph("NAJWYŻSZE WARTOŚCI W HEKSAGONACH", h1))
    # Dopisuje element na końcu listy.
    story.append(Paragraph(f"Atrybut: {metric_title}", body))
    # Dopisuje element na końcu listy.
    top = sorted(metric_values.items(), key=lambda item: item[1], reverse=True)[:15]
    # Zapisuje wynik w top. Pobiera element lub fragment z sorted(metric_values.items(), key=lambda item: item[1], reverse=True) według indeksu lub klucza.
    data = [["Nr", "Identyfikator H3", f"Wartość [{units}]"]]
    # Tworzy listę dla data.
    data.extend([[str(i), hid, fmt_num(v)] for i, (hid, v) in enumerate(top, 1)])
    # Dopisuje kolejne elementy do listy.
    story.append(_make_table(data, [42, 270, 174], regular, bold))
    # Dopisuje element na końcu listy.
    if selected_id:
    # Wykonuje blok, gdy selected_id.
        story.extend([Spacer(1, 10), Paragraph(f"Heksagon wskazany na mapie: <b>{selected_id}</b>", body)])
        # Dopisuje kolejne elementy do listy.
    story.extend([Spacer(1, 12), Paragraph("AGREGACJE WSZYSTKICH KLAS BDOT10K", h2),
    # Dopisuje kolejne elementy do listy.
                  Paragraph("Suma każdego atrybutu po heksagonach bieżącej siatki. Wartości punktowe na granicach heksagonów mogą zostać przypisane do więcej niż jednej komórki.", small)])
                  # Dalsza część wyrażenia lub tekstu w export_pdf.
    from bdot_names import metric_label
    # Udostępnia metric_label z modułu bdot_names.
    rows = [["Lp.", "Atrybut BDOT10K", "Suma", "Jednostka"]]
    # Tworzy listę dla rows.
    for i, col in enumerate(all_metric_names, 1):
    # Pobiera kolejno elementy z enumerate(all_metric_names, 1) i podstawia pod (i, col).
        unit = "m²" if col.startswith("area_") else "m" if col.startswith("length_") else "szt."
        # Zapisuje wynik w unit. Wybiera pierwszą wartość, gdy zachodzi col.startswith('area_'), w przeciwnym razie drugą.
        rows.append([str(i), Paragraph(metric_label(col), small), fmt_num(metric_totals.get(col, 0)), unit])
        # Dopisuje element na końcu listy.
    # Split table automatically over as many pages as needed.
    story.append(_make_table(rows, [33, 310, 113, 64], regular, bold))
    # Dopisuje element na końcu listy.

    # [NAUKA] Funkcja footer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: c, d.
    # Ważne wywołania w tym bloku: c.setFont, c.setFillColor, c.drawString, c.drawRightString, landscape.
    def footer(c, d):
    # Definiuje funkcję footer. Ciało wykona się przy wywołaniu.
        c.setFont(regular, 8)
        # Wywołuje c.setFont z podanymi argumentami.
        c.setFillColor(dim)
        # Wywołuje c.setFillColor z podanymi argumentami.
        c.drawString(17*mm, 9*mm, "PSIP • H3 / BDOT10K • Powiat miński • EPSG:3857")
        # Wywołuje c.drawString z podanymi argumentami.
        c.drawRightString(landscape(A4)[0] - 17*mm, 9*mm, f"Strona {d.page}")
        # Wywołuje c.drawRightString z podanymi argumentami.
        if osm_enabled:
        # Wykonuje blok, gdy osm_enabled.
            c.drawRightString(landscape(A4)[0] - 17*mm, 13*mm, attribution)
            # Wywołuje c.drawRightString z podanymi argumentami.
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    # Wywołuje doc.build z podanymi argumentami.


# [NAUKA] Funkcja _make_table grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: rows, widths, font, bold_font.
# Ważne wywołania w tym bloku: Table, t.setStyle, TableStyle, colors.HexColor.
def _make_table(rows, widths, font, bold_font):
# Definiuje funkcję _make_table. Ciało wykona się przy wywołaniu.
    from reportlab.lib import colors
    # Udostępnia colors z modułu reportlab.lib.
    from reportlab.platypus import Table, TableStyle
    # Udostępnia Table, TableStyle z modułu reportlab.platypus.
    t = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    # Zapisuje wynik w t. Wywołuje Table z podanymi argumentami.
    t.setStyle(TableStyle([
    # Wywołuje t.setStyle z podanymi argumentami.
        ("BACKGROUND",(0,0),(-1,0), colors.HexColor("#294154")),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("TEXTCOLOR",(0,0),(-1,0), colors.white),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("FONTNAME",(0,0),(-1,0),bold_font),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("FONTNAME",(0,1),(-1,-1),font),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("FONTSIZE",(0,0),(-1,-1),8),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#eff5f7")]),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("TOPPADDING",(0,0),(-1,-1),6),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("BOTTOMPADDING",(0,0),(-1,-1),6),
        # Dalsza część wyrażenia lub tekstu w _make_table.
        ("LINEBELOW",(0,-1),(-1,-1),.4,colors.HexColor("#c6d1d9")),
        # Dalsza część wyrażenia lub tekstu w _make_table.
    ]))
    # Domyka listę.
    return t
    # Kończy funkcję i zwraca t.
