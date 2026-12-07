"""Pure spatial operations for the desktop GIS; never writes to PostGIS."""
from dataclasses import dataclass, field
from pathlib import Path
import math
import uuid
import shapefile
from pyproj import CRS, Transformer, Geod
from PIL import Image, ImageDraw, ImageColor

TO_WGS = Transformer.from_crs(3857, 4326, always_xy=True)
GEOD = Geod(ellps='WGS84')

# [NAUKA] Funkcja lonlat grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: x, y.
# Ważne wywołania w tym bloku: TO_WGS.transform.
def lonlat(x, y):
    return TO_WGS.transform(x, y)

# [NAUKA] Oblicza odległość geodezyjną między punktami, zwracając metry.
# Wejście: a, b.
# Ważne wywołania w tym bloku: lonlat, abs, GEOD.inv.
def distance_m(a, b):
    x1,y1 = lonlat(*a); x2,y2 = lonlat(*b)
    return abs(GEOD.inv(x1,y1,x2,y2)[2])

# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację hit_feature.
# Wejście: feature, point, tolerance.
# Ważne wywołania w tym bloku: zip, any, max, math.hypot, line_hit.
def hit_feature(feature, point, tolerance):
    """Exact point/line/polygon hit after a cheap bounding-box check."""
    x,y=point;a,b,c,d=feature.bbox
    if not a-tolerance<=x<=c+tolerance or not b-tolerance<=y<=d+tolerance:return False
    geom=feature.geometry;typ=geom['type'];co=geom['coordinates']
    # [NAUKA] Funkcja ring_contains grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: ring.
    # Ważne wywołania w tym bloku: zip.
    def ring_contains(ring):
        inside=False
        for p,q in zip(ring,ring[1:]+ring[:1]):
            if (p[1]>y)!=(q[1]>y) and x<(q[0]-p[0])*(y-p[1])/(q[1]-p[1])+p[0]:inside=not inside
        return inside
    # [NAUKA] Funkcja line_hit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: line.
    # Ważne wywołania w tym bloku: zip, max, math.hypot, min.
    def line_hit(line):
        for p,q in zip(line,line[1:]):
            dx,dy=q[0]-p[0],q[1]-p[1];denom=dx*dx+dy*dy
            t=max(0,min(1,((x-p[0])*dx+(y-p[1])*dy)/denom)) if denom else 0
            if math.hypot(x-p[0]-t*dx,y-p[1]-t*dy)<=tolerance:return True
        return False
    if typ in ('Point','MultiPoint'):return any(math.hypot(x-p[0],y-p[1])<=tolerance for p in ([co] if typ=='Point' else co))
    if typ in ('LineString','MultiLineString'):return any(line_hit(line) for line in ([co] if typ=='LineString' else co))
    if typ in ('Polygon','MultiPolygon'):
        return any(poly and ring_contains(poly[0]) and not any(ring_contains(hole) for hole in poly[1:]) for poly in ([co] if typ=='Polygon' else co))
    return False

# [NAUKA] Funkcja geometry_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: geometry.
# Ważne wywołania w tym bloku: visit, isinstance, geometry.get, min, max.
def geometry_bounds(geometry):
    points=[]
    # [NAUKA] Funkcja visit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: c.
    # Ważne wywołania w tym bloku: isinstance, all, points.append, visit, len.
    def visit(c):
        if not c: return
        if isinstance(c[0], (int,float)):
            if len(c)>=2 and all(math.isfinite(v) for v in c[:2]): points.append(c[:2])
        else:
            for item in c: visit(item)
    visit(geometry.get('coordinates',[]))
    if not points: return None
    return min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)

# [NAUKA] Funkcja combine_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: bounds.
# Ważne wywołania w tym bloku: min, max.
def combine_bounds(bounds):
    rows=[b for b in bounds if b is not None]
    if not rows:return None
    return min(b[0] for b in rows),min(b[1] for b in rows),max(b[2] for b in rows),max(b[3] for b in rows)

@dataclass
class LocalFeature:
    geometry: dict
    attributes: dict
    bbox: tuple

@dataclass
class LocalLayer:
    name: str
    features: list = field(default_factory=list)
    fields: list = field(default_factory=list)
    key: str = field(default_factory=lambda:'local_'+uuid.uuid4().hex)
    visible: bool = True
    editable: bool = False
    dirty: bool = False
    revision: int = 0
    color: str = '#3182bd'
    point_size: int = 10
    point_symbol: str = 'circle'
    style: dict | None = None
    source: str = ''

    # [NAUKA] Funkcja bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: combine_bounds.
    @property
    def bounds(self): return combine_bounds(f.bbox for f in self.features)

# [NAUKA] Czyta geometrię i atrybuty SHP oraz przelicza współrzędne do układu używanego na mapie.
# Wejście: path, fallback_crs, encoding.
# Ważne wywołania w tym bloku: Path, path.with_suffix, prj.is_file, Transformer.from_crs, cpg.is_file.
def read_shp(path, fallback_crs='', encoding='utf-8'):
    path=Path(path)
    if not path.with_suffix('.dbf').is_file(): raise ValueError('Brak pliku .dbf obok SHP.')
    prj=path.with_suffix('.prj')
    if prj.is_file(): crs=CRS.from_wkt(prj.read_text(encoding='utf-8-sig'))
    elif fallback_crs.strip(): crs=CRS.from_user_input(fallback_crs.strip())
    else: raise ValueError('Brak .prj. Wpisz znany układ źródłowy, np. EPSG:2180. Nie zgadujemy układu.')
    tx=Transformer.from_crs(crs,3857,always_xy=True)
    # [NAUKA] Funkcja transform grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: c.
    # Ważne wywołania w tym bloku: isinstance, tx.transform, transform, all, ValueError.
    def transform(c):
        if not c:return c
        if isinstance(c[0],(int,float)):
            x,y=tx.transform(c[0],c[1],errcheck=True)
            if not all(math.isfinite(v) for v in (x,y)):raise ValueError('Nieprawidłowe współrzędne.')
            return [x,y]
        return [transform(v) for v in c]
    cpg=path.with_suffix('.cpg')
    if cpg.is_file():
        text=cpg.read_text(encoding='ascii',errors='ignore').strip()
        if text:encoding='utf-8' if text in ('65001','UTF-8','utf-8') else ('cp'+text if text.isdigit() else text)
    layer=LocalLayer(path.stem,source=str(path))
    with shapefile.Reader(str(path),encoding=encoding) as reader:
        layer.fields=[f[0] for f in reader.fields[1:]]
        for row in reader.iterShapeRecords():
            if row.shape.shapeType==0:continue
            geom=dict(row.shape.__geo_interface__)
            geom['coordinates']=transform(geom['coordinates'])
            bounds=geometry_bounds(geom)
            if bounds:layer.features.append(LocalFeature(geom,dict(zip(layer.fields,list(row.record))),bounds))
    if not layer.features:raise ValueError('Plik nie zawiera obsługiwanych geometrii.')
    return layer

# [NAUKA] Funkcja point_style grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: feature, color, size, symbol.
# Ważne wywołania w tym bloku: attrs.get, ImageColor.getrgb, max, min, int.
def point_style(feature, color='#3182bd', size=10, symbol='circle'):
    attrs=feature.attributes
    color=attrs.get('ps_color') or color
    try:ImageColor.getrgb(color)
    except (ValueError,TypeError):color='#3182bd'
    try:size=max(4,min(48,int(float(attrs.get('ps_size') or size))))
    except (ValueError,TypeError,OverflowError):size=10
    symbol=attrs.get('ps_symbol') or symbol
    if symbol not in ('circle','square','triangle','diamond','cross'):symbol='circle'
    return color,size,symbol

# [NAUKA] Funkcja draw_point grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: draw, x, y, color, size, symbol.
# Ważne wywołania w tym bloku: draw.rectangle, ImageColor.getrgb, draw.polygon, max, draw.line.
def draw_point(draw,x,y,color,size,symbol):
    r=size/2;fill=(*ImageColor.getrgb(color),255)
    if symbol=='square':draw.rectangle((x-r,y-r,x+r,y+r),fill=fill,outline='white',width=1)
    elif symbol=='triangle':draw.polygon([(x,y-r),(x+r,y+r),(x-r,y+r)],fill=fill,outline='white')
    elif symbol=='diamond':draw.polygon([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],fill=fill,outline='white')
    elif symbol=='cross':
        width=max(2,round(size/5));draw.line((x-r,y,x+r,y),fill=fill,width=width);draw.line((x,y-r,x,y+r),fill=fill,width=width)
    else:draw.ellipse((x-r,y-r,x+r,y+r),fill=fill,outline='white',width=1)

# [NAUKA] Zapisuje punkty i atrybuty do zestawu plików SHP; zapis obejmuje także dane o stylu punktów.
# Wejście: path, features, defaults.
# Ważne wywołania w tym bloku: Path(path).with_suffix, path.with_suffix('.prj').write_text, path.with_suffix('.cpg').write_text, shapefile.Writer, writer.field.
def write_points(path, features, defaults=None):
    """Write a complete UTF-8 point shapefile in EPSG:4326."""
    path=Path(path).with_suffix('.shp')
    with shapefile.Writer(str(path),shapeType=shapefile.POINT,encoding='utf-8') as writer:
        writer.field('id','N',12,0);writer.field('name','C',120)
        writer.field('ps_color','C',20);writer.field('ps_size','N',3,0);writer.field('ps_symbol','C',10)
        for i,f in enumerate(features,1):
            x,y=f.geometry['coordinates'];longitude,latitude=lonlat(x,y)
            color,size,symbol=point_style(f,**(defaults or {}))
            writer.point(longitude,latitude);writer.record(i,str(f.attributes.get('name',''))[:100],color,size,symbol)
    path.with_suffix('.prj').write_text(CRS.from_epsg(4326).to_wkt(version='WKT1_ESRI'),encoding='utf-8')
    path.with_suffix('.cpg').write_text('UTF-8',encoding='ascii')

# [NAUKA] Oblicza scenariusz analizy z wartości kryteriów i wag; wynik nie jest automatycznie nowym zapisem IOP v2 w bazie.
# Wejście: ids, columns, weights.
# Ważne wywołania w tym bloku: sum, dict.fromkeys, max, float, abs.
def analysis_values(ids, columns, weights):
    """Signed weighted mean of per-criterion maxima-normalized attributes."""
    active=[(key,float(weights.get(key,0))) for key in columns if weights.get(key,0)!=0]
    denom=sum(abs(w) for _,w in active)
    if not denom:return dict.fromkeys(ids,0.0)
    maxima={key:max((max(0,float(v or 0)) for v in columns[key]),default=0) for key,_ in active}
    return {hid:sum(w*max(0,float(columns[key][i] or 0))/maxima[key] for key,w in active if maxima[key]>0)/denom
            for i,hid in enumerate(ids)}

# [NAUKA] Funkcja ramp grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value, style.
# Ważne wywołania w tym bloku: max, tuple, ImageColor.getrgb, min, round.
def ramp(value, style):
    lo,mid,hi=style['min'],style['mid'],style['max']
    colors=[ImageColor.getrgb(c) for c in style['colors']]
    if value<=mid: a,b,t=colors[0],colors[1],(value-lo)/(mid-lo)
    else:a,b,t=colors[1],colors[2],(value-mid)/(hi-mid)
    t=max(0,min(1,t))
    return tuple(round(a[i]*(1-t)+b[i]*t) for i in range(3))

# [NAUKA] Funkcja draw_local grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: layer, center, scale, size.
# Ważne wywołania w tym bloku: Image.new, ImageDraw.Draw, ImageColor.getrgb, point_style, ramp.
def draw_local(layer,center,scale,size):
    image=Image.new('RGBA',size,(0,0,0,0));draw=ImageDraw.Draw(image)
    w,h=size;cx,cy=center
    extent=(cx-w/2/scale,cy-h/2/scale,cx+w/2/scale,cy+h/2/scale)
    # [NAUKA] Funkcja pixel grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: p.
    def pixel(p):return ((p[0]-cx)*scale+w/2,(cy-p[1])*scale+h/2)
    for feature in layer.features:
        a,b,c,d=feature.bbox
        if c<extent[0] or a>extent[2] or d<extent[1] or b>extent[3]:continue
        rgb=ImageColor.getrgb(layer.color)
        if layer.style:
            try:rgb=ramp(float(feature.attributes[layer.style['field']]),layer.style)
            except (TypeError,ValueError,KeyError):rgb=(150,150,150)
        geom=feature.geometry;typ=geom['type'];co=geom['coordinates']
        if typ in ('Point','MultiPoint'):
            color,size,symbol=point_style(feature,'#%02x%02x%02x'%rgb,layer.point_size,layer.point_symbol)
            for point in ([co] if typ=='Point' else co):
                x,y=pixel(point);draw_point(draw,x,y,color,size,symbol)
        elif typ in ('LineString','MultiLineString'):
            for line in ([co] if typ=='LineString' else co):
                if len(line)>1:draw.line([pixel(p) for p in line],fill=(*rgb,255),width=3)
        elif typ in ('Polygon','MultiPolygon'):
            for polygon in ([co] if typ=='Polygon' else co):
                if not polygon:continue
                outer=[pixel(p) for p in polygon[0]]
                if len(outer)>2:draw.polygon(outer,fill=(*rgb,150),outline=(*rgb,255))
                for hole in polygon[1:]:
                    if len(hole)>2:draw.polygon([pixel(p) for p in hole],fill=(0,0,0,0))
    return image
