import json
# Udostępnia json.
from pathlib import Path
# Udostępnia Path z modułu pathlib.

import h3
# Udostępnia h3.
from osgeo import ogr, osr
# Udostępnia ogr, osr z modułu osgeo.
from shapely.geometry import shape, mapping, Polygon
# Udostępnia shape, mapping, Polygon z modułu shapely.geometry.
from shapely.ops import unary_union
# Udostępnia unary_union z modułu shapely.ops.

SOURCE = Path("/data/powiat_minski.shp")
# Zapisuje wynik w SOURCE. Wywołuje Path z podanymi argumentami.
OUTPUT = Path("/tmp/h3_grids")
# Zapisuje wynik w OUTPUT. Wywołuje Path z podanymi argumentami.
RESOLUTIONS = (7, 8, 9)
# Tworzy krotkę dla RESOLUTIONS.


# [NAUKA] Wczytuje granicę powiatu z SHP, przelicza ją do WGS84 (EPSG:4326), scala poligony i sprawdza poprawność geometrii.
# Ważne wywołania w tym bloku: ogr.UseExceptions, ogr.Open, dataset.GetLayer, layer.GetSpatialRef, source_crs.Clone.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Przygotowanie granicy powiatu do dalszych obliczeń.
# JAK DZIAŁA: Otwiera SHP, odczytuje jego układ współrzędnych, przelicza geometrie na długość i
# szerokość geograficzną. Następnie scala części powiatu i sprawdza poprawność.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca jedną geometrię powiatu. Nie tworzy jeszcze heksagonów
# ani tabel w bazie.
def read_boundary():
# Definiuje funkcję read_boundary. Ciało wykona się przy wywołaniu.
    # [NAUKA] OGR będzie zgłaszać wyjątki Python zamiast tylko zwracać kod błędu.
    ogr.UseExceptions()
    # Wywołuje ogr.UseExceptions z podanymi argumentami.
    dataset = ogr.Open(str(SOURCE))
    # Zapisuje wynik w dataset. Wywołuje ogr.Open z podanymi argumentami.

    if dataset is None:
    # Wykonuje blok, gdy dataset is None.
        raise RuntimeError(f"Nie mozna otworzyc: {SOURCE}")
        # Zgłasza wyjątek i przerywa normalny przebieg.

    layer = dataset.GetLayer()
    # Zapisuje wynik w layer. Wywołuje dataset.GetLayer z podanymi argumentami.
    source_crs = layer.GetSpatialRef()
    # Zapisuje wynik w source_crs. Wywołuje layer.GetSpatialRef z podanymi argumentami.

    if source_crs is None:
    # Wykonuje blok, gdy source_crs is None.
        raise RuntimeError("Brak ukladu wspolrzednych pliku.")
        # Zgłasza wyjątek i przerywa normalny przebieg.

    source_crs = source_crs.Clone()
    # Zapisuje wynik w source_crs. Wywołuje source_crs.Clone z podanymi argumentami.
    # [NAUKA] Wymuszamy kolejność osi używaną w GIS, żeby nie zamienić długości z szerokością.
    source_crs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    # Wywołuje source_crs.SetAxisMappingStrategy z podanymi argumentami.

    target_crs = osr.SpatialReference()
    # Zapisuje wynik w target_crs. Wywołuje osr.SpatialReference z podanymi argumentami.
    target_crs.ImportFromEPSG(4326)
    # Wywołuje target_crs.ImportFromEPSG z podanymi argumentami.
    target_crs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    # Wywołuje target_crs.SetAxisMappingStrategy z podanymi argumentami.

    transform = osr.CoordinateTransformation(source_crs, target_crs)
    # Zapisuje wynik w transform. Wywołuje osr.CoordinateTransformation z podanymi argumentami.
    polygons = []
    # Tworzy listę dla polygons.

    for feature in layer:
    # Pobiera kolejno elementy z layer i podstawia pod feature.
        geometry = feature.GetGeometryRef()
        # Zapisuje wynik w geometry. Wywołuje feature.GetGeometryRef z podanymi argumentami.
        if geometry is None:
        # Wykonuje blok, gdy geometry is None.
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.

        geometry = geometry.Clone()
        # Zapisuje wynik w geometry. Wywołuje geometry.Clone z podanymi argumentami.
        # [NAUKA] Zmiana współrzędnych geometrii do docelowego układu; modyfikuje ten obiekt.
        geometry.Transform(transform)
        # Wywołuje geometry.Transform z podanymi argumentami.
        polygons.append(shape(json.loads(geometry.ExportToJson())))
        # Dopisuje element na końcu listy.

    if not polygons:
    # Wchodzi do bloku, jeśli polygons jest fałszywe lub puste.
        raise RuntimeError("Plik nie zawiera geometrii.")
        # Zgłasza wyjątek i przerywa normalny przebieg.

    # [NAUKA] Scalamy wszystkie części granicy; nie zakładamy, że powiat jest pojedynczym obiektem w SHP.
    boundary = unary_union(polygons)
    # Zapisuje wynik w boundary. Wywołuje unary_union z podanymi argumentami.

    if not boundary.is_valid:
    # Wchodzi do bloku, jeśli boundary.is_valid jest fałszywe lub puste.
        raise RuntimeError("Granica ma bledna geometrie.")
        # Zgłasza wyjątek i przerywa normalny przebieg.

    if boundary.geom_type not in ("Polygon", "MultiPolygon"):
    # Wykonuje blok, gdy boundary.geom_type not in ('Polygon', 'MultiPolygon').
        raise RuntimeError("Granica musi byc poligonem.")
        # Zgłasza wyjątek i przerywa normalny przebieg.

    return boundary
    # Kończy funkcję i zwraca boundary.


# [NAUKA] Tworzy komórki H3 przecinające granicę powiatu dla podanej rozdzielczości. Zwraca GeoJSON; na tym etapie pełne heksagony mogą wystawać poza granicę.
# Wejście: boundary, resolution.
# Ważne wywołania w tym bloku: h3.geo_to_h3shape, h3.h3shape_to_cells_experimental, sorted, mapping, Polygon.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Podział obszaru na komórki H3. Parametry to granica powiatu i poziom szczegółowości.
# JAK DZIAŁA: Przekazuje granicę do H3, wybiera przecinające ją komórki, pobiera ich narożniki i
# zapisuje każdą jako obiekt GeoJSON z identyfikatorem.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca kolekcję komórek. R9 daje drobniejsze komórki niż R7.
# Przycinanie do granicy następuje dopiero podczas agregacji.
def generate_grid(boundary, resolution):
# Definiuje funkcję generate_grid. Ciało wykona się przy wywołaniu.
    h3_shape = h3.geo_to_h3shape(mapping(boundary))
    # Zapisuje wynik w h3_shape. Wywołuje h3.geo_to_h3shape z podanymi argumentami.
    cells = h3.h3shape_to_cells_experimental(
    # Zapisuje wynik w cells. Wywołuje h3.h3shape_to_cells_experimental z podanymi argumentami.
        h3_shape, resolution, contain="overlap"
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. h3_shape, resolution, contain.
    )
    # Domyka nawias wcześniejszego wyrażenia lub wywołania.

    features = []
    # Tworzy listę dla features.

    for cell in sorted(cells):
    # Pobiera kolejno elementy z sorted(cells) i podstawia pod cell.
        coordinates = [
        # Zapisuje wynik w coordinates. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            (longitude, latitude)
            # Dalsza część wyrażenia lub tekstu w generate_grid.
            for latitude, longitude in h3.cell_to_boundary(cell)
            # Dalsza część wyrażenia lub tekstu w generate_grid.
        ]
        # Domyka listę.
        polygon = Polygon(coordinates)
        # Zapisuje wynik w polygon. Wywołuje Polygon z podanymi argumentami.

        features.append({
        # Dopisuje element na końcu listy.
            "type": "Feature",
            # Kolejna część danych lub definicji używanej w generate_grid.
            "properties": {
            # Kolejna część danych lub definicji używanej w generate_grid.
                "h3_id": cell,
                # Kolejna część danych lub definicji używanej w generate_grid.
                "resolution": resolution,
                # Kolejna część danych lub definicji używanej w generate_grid.
            },
            # Domyka słownik lub zbiór.
            "geometry": mapping(polygon),
            # Kolejna część danych lub definicji używanej w generate_grid.
        })
        # Domyka słownik lub zbiór.

    return {
    # Kończy funkcję i zwraca {'type': 'FeatureCollection', 'features': features}.
        "type": "FeatureCollection",
        # Kolejna część danych lub definicji używanej w generate_grid.
        "features": features,
        # Kolejna część danych lub definicji używanej w generate_grid.
    }
    # Domyka słownik lub zbiór.


# [NAUKA] Steruje odczytem granicy oraz generowaniem plików GeoJSON dla R7, R8 i R9.
# Ważne wywołania w tym bloku: read_boundary, OUTPUT.mkdir, generate_grid, destination.write_text, print.
def main():
# Steruje odczytem granicy oraz generowaniem plików GeoJSON dla R7, R8 i R9.
    boundary = read_boundary()
    # Zapisuje wynik w boundary. Wywołuje read_boundary z podanymi argumentami.
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Tworzy katalog.

    for resolution in RESOLUTIONS:
    # Pobiera kolejno elementy z RESOLUTIONS i podstawia pod resolution.
        grid = generate_grid(boundary, resolution)
        # Zapisuje wynik w grid. Wywołuje generate_grid z podanymi argumentami.
        destination = OUTPUT / f"h3_r{resolution}.geojson"
        # Zapisuje wynik w destination. Oblicza OUTPUT / f'h3_r{resolution}.geojson'.

        destination.write_text(
        # Zapisuje tekst do pliku.
            json.dumps(grid),
            # Dalsza część wyrażenia lub tekstu w main.
            encoding="utf-8",
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. encoding.
        )
        # Domyka nawias wcześniejszego wyrażenia lub wywołania.

        print(
        # Wyświetla komunikat lub wynik.
            f"H3 r{resolution}: {len(grid['features'])} komorek"
            f" -> {destination}",
            # Wiersz 1 bloku — Kolejna część danych lub definicji używanej w main.
            # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w main.
            flush=True,
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. flush.
        )
        # Domyka nawias wcześniejszego wyrażenia lub wywołania.


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
# Przy bezpośrednim uruchomieniu warunek jest prawdziwy. Import modułu nie otworzy drugiego okna.
    main()
    # Rozpoczyna tworzenie okna aplikacji.
