"""Pure spatial operations for the desktop GIS; never writes to PostGIS."""
# Tekst dokumentacji.
from dataclasses import dataclass, field
# Udostępnia dataclass, field z modułu dataclasses.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
import math
# Udostępnia math.
import uuid
# Udostępnia uuid.
import shapefile
# Udostępnia shapefile.
from pyproj import CRS, Transformer, Geod
# Udostępnia CRS, Transformer, Geod z modułu pyproj.
from PIL import Image, ImageDraw, ImageColor
# Udostępnia Image, ImageDraw, ImageColor z modułu PIL.

TO_WGS = Transformer.from_crs(3857, 4326, always_xy=True)
# Zapisuje wynik w TO_WGS. Wywołuje Transformer.from_crs z podanymi argumentami.
GEOD = Geod(ellps='WGS84')
# Zapisuje wynik w GEOD. Wywołuje Geod z podanymi argumentami.

# [NAUKA] Funkcja lonlat grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: x, y.
# Ważne wywołania w tym bloku: TO_WGS.transform.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Przejście z układu mapy 3857 do długości i szerokości geograficznej.
# JAK DZIAŁA: Wykorzystuje wcześniej przygotowany Transformer z biblioteki pyproj.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca dwie współrzędne w stopniach, potrzebne np. do pomiaru
# geodezyjnego.
def lonlat(x, y):
# Definiuje funkcję lonlat. Ciało wykona się przy wywołaniu.
    return TO_WGS.transform(x, y)
    # Kończy funkcję i zwraca TO_WGS.transform(x, y). Przelicza współrzędne między układami.

# [NAUKA] Oblicza odległość geodezyjną między punktami, zwracając metry.
# Wejście: a, b.
# Ważne wywołania w tym bloku: lonlat, abs, GEOD.inv.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Obliczenie rzeczywistej odległości dwóch punktów na modelu Ziemi.
# JAK DZIAŁA: Najpierw zamienia współrzędne mapy na długość i szerokość geograficzną. GEOD.inv wylicza
# kierunki i odległość; funkcja wybiera odległość z wyniku.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca liczbę metrów. To dokładniejsze podejście niż traktowanie
# pikseli albo jednostek 3857 jako lokalnej odległości w terenie.
def distance_m(a, b):
# Definiuje funkcję distance_m. Ciało wykona się przy wywołaniu.
    x1,y1 = lonlat(*a); x2,y2 = lonlat(*b)
    # Zapisuje wynik w (x1, y1). Wywołuje lonlat z podanymi argumentami. Zapisuje wynik w (x2, y2). Wywołuje lonlat z podanymi argumentami.
    return abs(GEOD.inv(x1,y1,x2,y2)[2])
    # Kończy funkcję i zwraca abs(GEOD.inv(x1, y1, x2, y2)[2]). Wywołuje abs z podanymi argumentami.

# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację hit_feature.
# Wejście: feature, point, tolerance.
# Ważne wywołania w tym bloku: zip, any, max, math.hypot, line_hit.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Sprawdzenie, czy kliknięcie trafiło w obiekt.
# JAK DZIAŁA: Najpierw szybko sprawdza prostokąt wokół obiektu. Potem dla punktu sprawdza odległość,
# dla linii odległość od odcinka, a dla poligonu wnętrze z uwzględnieniem dziur.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca True albo False. tolerance pozwala kliknąć blisko
# cienkiej linii, zamiast idealnie w jej matematyczną oś.
def hit_feature(feature, point, tolerance):
# Definiuje funkcję hit_feature. Ciało wykona się przy wywołaniu.
    """Exact point/line/polygon hit after a cheap bounding-box check."""
    # Tekst dokumentacji.
    x,y=point;a,b,c,d=feature.bbox
    # Zapisuje wynik w (x, y).  Zapisuje wynik w (a, b, c, d).
    if not a-tolerance<=x<=c+tolerance or not b-tolerance<=y<=d+tolerance:return False
    # Wykonuje blok, gdy not a - tolerance <= x <= c + tolerance or not b - tolerance <= y <= d + tolerance. Kończy funkcję i zwraca False.
    geom=feature.geometry;typ=geom['type'];co=geom['coordinates']
    # Zapisuje wynik w geom.  Zapisuje wynik w typ. Pobiera element lub fragment z geom według indeksu lub klucza. Zapisuje wynik w co. Pobiera element lub fragment z geom według indeksu lub klucza.
    # [NAUKA] Funkcja ring_contains grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: ring.
    # Ważne wywołania w tym bloku: zip.
    def ring_contains(ring):
    # Definiuje funkcję ring_contains. Ciało wykona się przy wywołaniu.
        inside=False
        # Ustawia inside na wartość logiczną False.
        for p,q in zip(ring,ring[1:]+ring[:1]):
        # Pobiera kolejno elementy z zip(ring, ring[1:] + ring[:1]) i podstawia pod (p, q).
            if (p[1]>y)!=(q[1]>y) and x<(q[0]-p[0])*(y-p[1])/(q[1]-p[1])+p[0]:inside=not inside
            # Wykonuje blok, gdy (p[1] > y) != (q[1] > y) and x < (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]) + p[0]. Zapisuje wynik w inside.
        return inside
        # Kończy funkcję i zwraca inside.
    # [NAUKA] Funkcja line_hit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: line.
    # Ważne wywołania w tym bloku: zip, max, math.hypot, min.
    def line_hit(line):
    # Definiuje funkcję line_hit. Ciało wykona się przy wywołaniu.
        for p,q in zip(line,line[1:]):
        # Pobiera kolejno elementy z zip(line, line[1:]) i podstawia pod (p, q).
            dx,dy=q[0]-p[0],q[1]-p[1];denom=dx*dx+dy*dy
            # Tworzy krotkę dla (dx, dy). Zapisuje wynik w denom. Oblicza dx * dx + dy * dy.
            t=max(0,min(1,((x-p[0])*dx+(y-p[1])*dy)/denom)) if denom else 0
            # Zapisuje wynik w t. Wybiera pierwszą wartość, gdy zachodzi denom, w przeciwnym razie drugą.
            if math.hypot(x-p[0]-t*dx,y-p[1]-t*dy)<=tolerance:return True
            # Wykonuje blok, gdy math.hypot(x - p[0] - t * dx, y - p[1] - t * dy) <= tolerance. Kończy funkcję i zwraca True.
        return False
        # Kończy funkcję i zwraca False.
    if typ in ('Point','MultiPoint'):return any(math.hypot(x-p[0],y-p[1])<=tolerance for p in ([co] if typ=='Point' else co))
    # Wykonuje blok, gdy typ in ('Point', 'MultiPoint'). Kończy funkcję i zwraca any((math.hypot(x - p[0], y - p[1]) <= tolerance for p in ([co] if typ == 'Point' else co))). Wywołuje any z podanymi argumentami.
    if typ in ('LineString','MultiLineString'):return any(line_hit(line) for line in ([co] if typ=='LineString' else co))
    # Wykonuje blok, gdy typ in ('LineString', 'MultiLineString'). Kończy funkcję i zwraca any((line_hit(line) for line in ([co] if typ == 'LineString' else co))). Wywołuje any z podanymi argumentami.
    if typ in ('Polygon','MultiPolygon'):
    # Wykonuje blok, gdy typ in ('Polygon', 'MultiPolygon').
        return any(poly and ring_contains(poly[0]) and not any(ring_contains(hole) for hole in poly[1:]) for poly in ([co] if typ=='Polygon' else co))
        # Kończy funkcję i zwraca any((poly and ring_contains(poly[0]) and (not any((ring_contains(hole) for hole in poly[1:]))) . Wywołuje any z podanymi argumentami.
    return False
    # Kończy funkcję i zwraca False.

# [NAUKA] Funkcja geometry_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: geometry.
# Ważne wywołania w tym bloku: visit, isinstance, geometry.get, min, max.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Znalezienie prostokąta obejmującego geometrię.
# JAK DZIAŁA: Przechodzi przez zagnieżdżone listy współrzędnych, zbiera poprawne punkty i wybiera
# najmniejsze i największe X oraz Y.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca minX, minY, maxX, maxY albo None. Prostokąt przydaje się
# do przybliżenia i szybkiego odrzucania niewidocznych obiektów.
def geometry_bounds(geometry):
# Definiuje funkcję geometry_bounds. Ciało wykona się przy wywołaniu.
    points=[]
    # Tworzy listę dla points.
    # [NAUKA] Funkcja visit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: c.
    # Ważne wywołania w tym bloku: isinstance, all, points.append, visit, len.
    def visit(c):
    # Definiuje funkcję visit. Ciało wykona się przy wywołaniu.
        if not c: return
        # Wchodzi do bloku, jeśli c jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
        if isinstance(c[0], (int,float)):
        # Wykonuje blok, gdy isinstance(c[0], (int, float)).
            if len(c)>=2 and all(math.isfinite(v) for v in c[:2]): points.append(c[:2])
            # Wykonuje blok, gdy len(c) >= 2 and all((math.isfinite(v) for v in c[:2])). Dopisuje element na końcu listy.
        else:
        # Wariant alternatywny.
            for item in c: visit(item)
            # Pobiera kolejno elementy z c i podstawia pod item. Wywołuje visit z podanymi argumentami.
    visit(geometry.get('coordinates',[]))
    # Wywołuje visit z podanymi argumentami.
    if not points: return None
    # Wchodzi do bloku, jeśli points jest fałszywe lub puste. Kończy funkcję i zwraca None.
    return min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)
    # Kończy funkcję i zwraca (min((x for x, y in points)), min((y for x, y in points)), max((x for x, y in points)), max((y .

# [NAUKA] Funkcja combine_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: bounds.
# Ważne wywołania w tym bloku: min, max.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Wyznaczenie wspólnego zasięgu wielu obiektów.
# JAK DZIAŁA: Pomija brakujące prostokąty i szuka najbardziej skrajnych granic spośród pozostałych.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca prostokąt obejmujący całą warstwę, a nie sumę powierzchni
# obiektów.
def combine_bounds(bounds):
# Definiuje funkcję combine_bounds. Ciało wykona się przy wywołaniu.
    rows=[b for b in bounds if b is not None]
    # Zapisuje wynik w rows. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    if not rows:return None
    # Wchodzi do bloku, jeśli rows jest fałszywe lub puste. Kończy funkcję i zwraca None.
    return min(b[0] for b in rows),min(b[1] for b in rows),max(b[2] for b in rows),max(b[3] for b in rows)
    # Kończy funkcję i zwraca (min((b[0] for b in rows)), min((b[1] for b in rows)), max((b[2] for b in rows)), max((b[3] for.

@dataclass
# Dekorator zmienia sposób działania poniższej definicji.
class LocalFeature:
# Definiuje klasę LocalFeature.
    geometry: dict
    # Deklaruje geometry typu dict.
    attributes: dict
    # Deklaruje attributes typu dict.
    bbox: tuple
    # Deklaruje bbox typu tuple.

@dataclass
# Dekorator zmienia sposób działania poniższej definicji.
class LocalLayer:
# Definiuje klasę LocalLayer.
    name: str
    # Deklaruje name typu str.
    features: list = field(default_factory=list)
    # Deklaruje features typu list.
    fields: list = field(default_factory=list)
    # Deklaruje fields typu list.
    key: str = field(default_factory=lambda:'local_'+uuid.uuid4().hex)
    # Deklaruje key typu str.
    visible: bool = True
    # Deklaruje visible typu bool.
    editable: bool = False
    # Deklaruje editable typu bool.
    dirty: bool = False
    # Deklaruje dirty typu bool.
    revision: int = 0
    # Deklaruje revision typu int.
    color: str = '#3182bd'
    # Deklaruje color typu str.
    point_size: int = 10
    # Deklaruje point_size typu int.
    point_symbol: str = 'circle'
    # Deklaruje point_symbol typu str.
    style: dict | None = None
    # Deklaruje style typu dict | None.
    source: str = ''
    # Deklaruje source typu str.

    # [NAUKA] Funkcja bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: combine_bounds.
    @property
    # Dekorator zmienia sposób działania poniższej definicji.
    def bounds(self): return combine_bounds(f.bbox for f in self.features)
    # Definiuje funkcję bounds. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu. Kończy funkcję i zwraca combine_bounds((f.bbox for f in self.features)). Wywołuje combine_bounds z podanymi argumentami.

# [NAUKA] Czyta geometrię i atrybuty SHP oraz przelicza współrzędne do układu używanego na mapie.
# Wejście: path, fallback_crs, encoding.
# Ważne wywołania w tym bloku: Path, path.with_suffix, prj.is_file, Transformer.from_crs, cpg.is_file.
def read_shp(path, fallback_crs='', encoding='utf-8'):
# Czyta geometrię i atrybuty SHP oraz przelicza współrzędne do układu używanego na mapie.
    path=Path(path)
    # Zapisuje wynik w path. Wywołuje Path z podanymi argumentami.
    if not path.with_suffix('.dbf').is_file(): raise ValueError('Brak pliku .dbf obok SHP.')
    # Wchodzi do bloku, jeśli path.with_suffix('.dbf').is_file() jest fałszywe lub puste. Zgłasza wyjątek i przerywa normalny przebieg.
    prj=path.with_suffix('.prj')
    # Zapisuje wynik w prj. Wywołuje path.with_suffix z podanymi argumentami.
    if prj.is_file(): crs=CRS.from_wkt(prj.read_text(encoding='utf-8-sig'))
    # Wykonuje blok, gdy prj.is_file(). Zapisuje wynik w crs. Wywołuje CRS.from_wkt z podanymi argumentami.
    elif fallback_crs.strip(): crs=CRS.from_user_input(fallback_crs.strip())
    # Wykonuje blok, gdy fallback_crs.strip(). Zapisuje wynik w crs. Wywołuje CRS.from_user_input z podanymi argumentami.
    else: raise ValueError('Brak .prj. Wpisz znany układ źródłowy, np. EPSG:2180. Nie zgadujemy układu.')
    # Wariant alternatywny. Zgłasza wyjątek i przerywa normalny przebieg.
    tx=Transformer.from_crs(crs,3857,always_xy=True)
    # Zapisuje wynik w tx. Wywołuje Transformer.from_crs z podanymi argumentami.
    # [NAUKA] Funkcja transform grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: c.
    # Ważne wywołania w tym bloku: isinstance, tx.transform, transform, all, ValueError.
    def transform(c):
    # Definiuje funkcję transform. Ciało wykona się przy wywołaniu.
        if not c:return c
        # Wchodzi do bloku, jeśli c jest fałszywe lub puste. Kończy funkcję i zwraca c.
        if isinstance(c[0],(int,float)):
        # Wykonuje blok, gdy isinstance(c[0], (int, float)).
            x,y=tx.transform(c[0],c[1],errcheck=True)
            # Zapisuje wynik w (x, y). Przelicza współrzędne między układami.
            if not all(math.isfinite(v) for v in (x,y)):raise ValueError('Nieprawidłowe współrzędne.')
            # Wchodzi do bloku, jeśli all((math.isfinite(v) for v in (x, y))) jest fałszywe lub puste. Zgłasza wyjątek i przerywa normalny przebieg.
            return [x,y]
            # Kończy funkcję i zwraca [x, y].
        return [transform(v) for v in c]
        # Kończy funkcję i zwraca [transform(v) for v in c]. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    cpg=path.with_suffix('.cpg')
    # Zapisuje wynik w cpg. Wywołuje path.with_suffix z podanymi argumentami.
    if cpg.is_file():
    # Wykonuje blok, gdy cpg.is_file().
        text=cpg.read_text(encoding='ascii',errors='ignore').strip()
        # Zapisuje wynik w text. Usuwa wskazane znaki z obu końców tekstu, domyślnie białe znaki.
        if text:encoding='utf-8' if text in ('65001','UTF-8','utf-8') else ('cp'+text if text.isdigit() else text)
        # Wykonuje blok, gdy text. Zapisuje wynik w encoding. Wybiera pierwszą wartość, gdy zachodzi text in ('65001', 'UTF-8', 'utf-8'), w przeciwnym razie drugą.
    layer=LocalLayer(path.stem,source=str(path))
    # Zapisuje wynik w layer. Wywołuje LocalLayer z podanymi argumentami.
    with shapefile.Reader(str(path),encoding=encoding) as reader:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        layer.fields=[f[0] for f in reader.fields[1:]]
        # Zapisuje wynik w layer.fields. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        for row in reader.iterShapeRecords():
        # Pobiera kolejno elementy z reader.iterShapeRecords() i podstawia pod row.
            if row.shape.shapeType==0:continue
            # Wykonuje blok, gdy row.shape.shapeType == 0. Pomija resztę tej iteracji i przechodzi do następnej.
            geom=dict(row.shape.__geo_interface__)
            # Zapisuje wynik w geom. Wywołuje dict z podanymi argumentami.
            geom['coordinates']=transform(geom['coordinates'])
            # Zapisuje wynik w geom['coordinates']. Przelicza współrzędne między układami.
            bounds=geometry_bounds(geom)
            # Zapisuje wynik w bounds. Wywołuje geometry_bounds z podanymi argumentami.
            if bounds:layer.features.append(LocalFeature(geom,dict(zip(layer.fields,list(row.record))),bounds))
            # Wykonuje blok, gdy bounds. Dopisuje element na końcu listy.
    if not layer.features:raise ValueError('Plik nie zawiera obsługiwanych geometrii.')
    # Wchodzi do bloku, jeśli layer.features jest fałszywe lub puste. Zgłasza wyjątek i przerywa normalny przebieg.
    return layer
    # Kończy funkcję i zwraca layer.

# [NAUKA] Funkcja point_style grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: feature, color, size, symbol.
# Ważne wywołania w tym bloku: attrs.get, ImageColor.getrgb, max, min, int.
def point_style(feature, color='#3182bd', size=10, symbol='circle'):
# Definiuje funkcję point_style. Ciało wykona się przy wywołaniu.
    attrs=feature.attributes
    # Zapisuje wynik w attrs.
    color=attrs.get('ps_color') or color
    # Zapisuje wynik w color.
    try:ImageColor.getrgb(color)
    # Rozpoczyna operacje, których błędy przechwyci except. Wywołuje ImageColor.getrgb z podanymi argumentami.
    except (ValueError,TypeError):color='#3182bd'
    # Obsługuje wyjątek (ValueError, TypeError). Ustawia color na podany tekst.
    try:size=max(4,min(48,int(float(attrs.get('ps_size') or size))))
    # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje wynik w size. Wybiera największą wartość.
    except (ValueError,TypeError,OverflowError):size=10
    # Obsługuje wyjątek (ValueError, TypeError, OverflowError). Ustawia size na 10.
    symbol=attrs.get('ps_symbol') or symbol
    # Zapisuje wynik w symbol.
    if symbol not in ('circle','square','triangle','diamond','cross'):symbol='circle'
    # Wykonuje blok, gdy symbol not in ('circle', 'square', 'triangle', 'diamond', 'cross'). Ustawia symbol na podany tekst.
    return color,size,symbol
    # Kończy funkcję i zwraca (color, size, symbol).

# [NAUKA] Funkcja draw_point grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: draw, x, y, color, size, symbol.
# Ważne wywołania w tym bloku: draw.rectangle, ImageColor.getrgb, draw.polygon, max, draw.line.
def draw_point(draw,x,y,color,size,symbol):
# Definiuje funkcję draw_point. Ciało wykona się przy wywołaniu.
    r=size/2;fill=(*ImageColor.getrgb(color),255)
    # Zapisuje wynik w r. Oblicza size / 2. Tworzy krotkę dla fill.
    if symbol=='square':draw.rectangle((x-r,y-r,x+r,y+r),fill=fill,outline='white',width=1)
    # Wykonuje blok, gdy symbol == 'square'. Wywołuje draw.rectangle z podanymi argumentami.
    elif symbol=='triangle':draw.polygon([(x,y-r),(x+r,y+r),(x-r,y+r)],fill=fill,outline='white')
    # Wykonuje blok, gdy symbol == 'triangle'. Wywołuje draw.polygon z podanymi argumentami.
    elif symbol=='diamond':draw.polygon([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],fill=fill,outline='white')
    # Wykonuje blok, gdy symbol == 'diamond'. Wywołuje draw.polygon z podanymi argumentami.
    elif symbol=='cross':
    # Wykonuje blok, gdy symbol == 'cross'.
        width=max(2,round(size/5));draw.line((x-r,y,x+r,y),fill=fill,width=width);draw.line((x,y-r,x,y+r),fill=fill,width=width)
        # Zapisuje wynik w width. Wybiera największą wartość. Wywołuje draw.line z podanymi argumentami. Wywołuje draw.line z podanymi argumentami.
    else:draw.ellipse((x-r,y-r,x+r,y+r),fill=fill,outline='white',width=1)
    # Wariant alternatywny. Wywołuje draw.ellipse z podanymi argumentami.

# [NAUKA] Zapisuje punkty i atrybuty do zestawu plików SHP; zapis obejmuje także dane o stylu punktów.
# Wejście: path, features, defaults.
# Ważne wywołania w tym bloku: Path(path).with_suffix, path.with_suffix('.prj').write_text, path.with_suffix('.cpg').write_text, shapefile.Writer, writer.field.
def write_points(path, features, defaults=None):
# Zapisuje punkty i atrybuty do zestawu plików SHP; zapis obejmuje także dane o stylu punktów.
    """Write a complete UTF-8 point shapefile in EPSG:4326."""
    # Tekst dokumentacji.
    path=Path(path).with_suffix('.shp')
    # Zapisuje wynik w path. Wywołuje Path(path).with_suffix z podanymi argumentami.
    with shapefile.Writer(str(path),shapeType=shapefile.POINT,encoding='utf-8') as writer:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        writer.field('id','N',12,0);writer.field('name','C',120)
        # Wywołuje writer.field z podanymi argumentami. Wywołuje writer.field z podanymi argumentami.
        writer.field('ps_color','C',20);writer.field('ps_size','N',3,0);writer.field('ps_symbol','C',10)
        # Wywołuje writer.field z podanymi argumentami. Wywołuje writer.field z podanymi argumentami. Wywołuje writer.field z podanymi argumentami.
        for i,f in enumerate(features,1):
        # Pobiera kolejno elementy z enumerate(features, 1) i podstawia pod (i, f).
            x,y=f.geometry['coordinates'];longitude,latitude=lonlat(x,y)
            # Zapisuje wynik w (x, y). Pobiera element lub fragment z f.geometry według indeksu lub klucza. Zapisuje wynik w (longitude, latitude). Wywołuje lonlat z podanymi argumentami.
            color,size,symbol=point_style(f,**(defaults or {}))
            # Zapisuje wynik w (color, size, symbol). Wywołuje point_style z podanymi argumentami.
            writer.point(longitude,latitude);writer.record(i,str(f.attributes.get('name',''))[:100],color,size,symbol)
            # Wywołuje writer.point z podanymi argumentami. Wywołuje writer.record z podanymi argumentami.
    path.with_suffix('.prj').write_text(CRS.from_epsg(4326).to_wkt(version='WKT1_ESRI'),encoding='utf-8')
    # Zapisuje tekst do pliku.
    path.with_suffix('.cpg').write_text('UTF-8',encoding='ascii')
    # Zapisuje tekst do pliku.

# [NAUKA] Oblicza scenariusz analizy z wartości kryteriów i wag; wynik nie jest automatycznie nowym zapisem IOP v2 w bazie.
# Wejście: ids, columns, weights.
# Ważne wywołania w tym bloku: sum, dict.fromkeys, max, float, abs.
def analysis_values(ids, columns, weights):
# Oblicza scenariusz analizy z wartości kryteriów i wag; wynik nie jest automatycznie nowym zapisem IOP v2 w bazie.
    """Signed weighted mean of per-criterion maxima-normalized attributes."""
    # Tekst dokumentacji.
    active=[(key,float(weights.get(key,0))) for key in columns if weights.get(key,0)!=0]
    # Zostawia kolumny o niezerowej wadze. Brak wagi oznacza zero.
    denom=sum(abs(w) for _,w in active)
    # Sumuje wartości bezwzględne wag, więc dodatnie i ujemne wagi nie anulują się w mianowniku.
    if not denom:return dict.fromkeys(ids,0.0)
    # Gdy wszystkie wagi są zerowe, każda komórka dostaje wynik 0. Chroni przed dzieleniem przez zero.
    maxima={key:max((max(0,float(v or 0)) for v in columns[key]),default=0) for key,_ in active}
    # Wyznacza maksimum każdej aktywnej kolumny. Braki i wartości ujemne traktuje jak zero.
    return {hid:sum(w*max(0,float(columns[key][i] or 0))/maxima[key] for key,w in active if maxima[key]>0)/denom
    # Dzieli wartość przez maksimum kolumny, mnoży przez wagę i sumuje. Pomija zerowe maksima w liczniku. Dzieli sumę przez sumę modułów wag.
            for i,hid in enumerate(ids)}
            # Łączy indeks wiersza z identyfikatorem H3. Powstaje słownik wyników dla wszystkich komórek.

# [NAUKA] Funkcja ramp grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value, style.
# Ważne wywołania w tym bloku: max, tuple, ImageColor.getrgb, min, round.
def ramp(value, style):
# Definiuje funkcję ramp. Ciało wykona się przy wywołaniu.
    lo,mid,hi=style['min'],style['mid'],style['max']
    # Tworzy krotkę dla (lo, mid, hi).
    colors=[ImageColor.getrgb(c) for c in style['colors']]
    # Zapisuje wynik w colors. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    if value<=mid: a,b,t=colors[0],colors[1],(value-lo)/(mid-lo)
    # Wykonuje blok, gdy value <= mid. Tworzy krotkę dla (a, b, t).
    else:a,b,t=colors[1],colors[2],(value-mid)/(hi-mid)
    # Wariant alternatywny. Tworzy krotkę dla (a, b, t).
    t=max(0,min(1,t))
    # Zapisuje wynik w t. Wybiera największą wartość.
    return tuple(round(a[i]*(1-t)+b[i]*t) for i in range(3))
    # Kończy funkcję i zwraca tuple((round(a[i] * (1 - t) + b[i] * t) for i in range(3))). Wywołuje tuple z podanymi argumentami.

# [NAUKA] Funkcja draw_local grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: layer, center, scale, size.
# Ważne wywołania w tym bloku: Image.new, ImageDraw.Draw, ImageColor.getrgb, point_style, ramp.
def draw_local(layer,center,scale,size):
# Definiuje funkcję draw_local. Ciało wykona się przy wywołaniu.
    image=Image.new('RGBA',size,(0,0,0,0));draw=ImageDraw.Draw(image)
    # Zapisuje wynik w image. Wywołuje Image.new z podanymi argumentami. Zapisuje wynik w draw. Wywołuje ImageDraw.Draw z podanymi argumentami.
    w,h=size;cx,cy=center
    # Zapisuje wynik w (w, h).  Zapisuje wynik w (cx, cy).
    extent=(cx-w/2/scale,cy-h/2/scale,cx+w/2/scale,cy+h/2/scale)
    # Tworzy krotkę dla extent.
    # [NAUKA] Funkcja pixel grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: p.
    def pixel(p):return ((p[0]-cx)*scale+w/2,(cy-p[1])*scale+h/2)
    # Definiuje funkcję pixel. Ciało wykona się przy wywołaniu. Kończy funkcję i zwraca ((p[0] - cx) * scale + w / 2, (cy - p[1]) * scale + h / 2).
    for feature in layer.features:
    # Pobiera kolejno elementy z layer.features i podstawia pod feature.
        a,b,c,d=feature.bbox
        # Zapisuje wynik w (a, b, c, d).
        if c<extent[0] or a>extent[2] or d<extent[1] or b>extent[3]:continue
        # Wykonuje blok, gdy c < extent[0] or a > extent[2] or d < extent[1] or (b > extent[3]). Pomija resztę tej iteracji i przechodzi do następnej.
        rgb=ImageColor.getrgb(layer.color)
        # Zapisuje wynik w rgb. Wywołuje ImageColor.getrgb z podanymi argumentami.
        if layer.style:
        # Wykonuje blok, gdy layer.style.
            try:rgb=ramp(float(feature.attributes[layer.style['field']]),layer.style)
            # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje wynik w rgb. Wywołuje ramp z podanymi argumentami.
            except (TypeError,ValueError,KeyError):rgb=(150,150,150)
            # Obsługuje wyjątek (TypeError, ValueError, KeyError). Tworzy krotkę dla rgb.
        geom=feature.geometry;typ=geom['type'];co=geom['coordinates']
        # Zapisuje wynik w geom.  Zapisuje wynik w typ. Pobiera element lub fragment z geom według indeksu lub klucza. Zapisuje wynik w co. Pobiera element lub fragment z geom według indeksu lub klucza.
        if typ in ('Point','MultiPoint'):
        # Wykonuje blok, gdy typ in ('Point', 'MultiPoint').
            color,size,symbol=point_style(feature,'#%02x%02x%02x'%rgb,layer.point_size,layer.point_symbol)
            # Zapisuje wynik w (color, size, symbol). Wywołuje point_style z podanymi argumentami.
            for point in ([co] if typ=='Point' else co):
            # Pobiera kolejno elementy z [co] if typ == 'Point' else co i podstawia pod point.
                x,y=pixel(point);draw_point(draw,x,y,color,size,symbol)
                # Zapisuje wynik w (x, y). Wywołuje pixel z podanymi argumentami. Wywołuje draw_point z podanymi argumentami.
        elif typ in ('LineString','MultiLineString'):
        # Wykonuje blok, gdy typ in ('LineString', 'MultiLineString').
            for line in ([co] if typ=='LineString' else co):
            # Pobiera kolejno elementy z [co] if typ == 'LineString' else co i podstawia pod line.
                if len(line)>1:draw.line([pixel(p) for p in line],fill=(*rgb,255),width=3)
                # Wykonuje blok, gdy len(line) > 1. Wywołuje draw.line z podanymi argumentami.
        elif typ in ('Polygon','MultiPolygon'):
        # Wykonuje blok, gdy typ in ('Polygon', 'MultiPolygon').
            for polygon in ([co] if typ=='Polygon' else co):
            # Pobiera kolejno elementy z [co] if typ == 'Polygon' else co i podstawia pod polygon.
                if not polygon:continue
                # Wchodzi do bloku, jeśli polygon jest fałszywe lub puste. Pomija resztę tej iteracji i przechodzi do następnej.
                outer=[pixel(p) for p in polygon[0]]
                # Zapisuje wynik w outer. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                if len(outer)>2:draw.polygon(outer,fill=(*rgb,150),outline=(*rgb,255))
                # Wykonuje blok, gdy len(outer) > 2. Wywołuje draw.polygon z podanymi argumentami.
                for hole in polygon[1:]:
                # Pobiera kolejno elementy z polygon[1:] i podstawia pod hole.
                    if len(hole)>2:draw.polygon([pixel(p) for p in hole],fill=(0,0,0,0))
                    # Wykonuje blok, gdy len(hole) > 2. Wywołuje draw.polygon z podanymi argumentami.
    return image
    # Kończy funkcję i zwraca image.
