"""Prepare Berlin's second level from Overpass relations, checking codes and parents."""
import json
from pathlib import Path
import sys
from shapely.geometry import Polygon
from lib import geo, overpass

ROOT = Path(__file__).resolve().parents[1]
PARENTS = [16347,55764,164723,404538,16343,55734,158437,162902,55754,164712,404554,16334]
QUERY = 'rel[admin_level=10][boundary=administrative](52.32,13.08,52.69,13.79);out geom;'


def build(rows):
    parents = json.loads((ROOT/'data/europe.json').read_text(encoding='utf8'))
    result = {}
    for row in rows:
        code = row["tags"].get("ref:DE-BE:OT")
        if not code:
            continue
        pid = 'rel_' + str(PARENTS[int(code[:2])-1])
        parent = parents[pid]
        g = geo.overpass_to_geometry(row)
        # The parent is a simplified preview, so shared edges can differ slightly.
        if not g or g.intersection(Polygon(parent["polygon"]).buffer(0)).area < g.area * .9:
            raise ValueError(f"Check parent for {code}: {row['tags']['name']}")
        geom,_ = geo.simplify_to_target(g)
        polygons = sorted(geo._iter_polygons(geom),key=lambda p:-p.area)
        rings = [[[round(x,6),round(y,6)] for x,y in r.coords]
                 for p in polygons for r in [p.exterior,*p.interiors]]
        key = f"rel_{row['id']}"
        result[key] = dict(id=key,name=row['tags']['name'],city='Берлин',country='Германия',
            parent=pid,code=code,category='district',slug='berlin_'+str(row['id']),
            center=geo.centroid_lonlat(g),areaKm2=geo.geojson_area_km2(g),polygon=rings[0],rings=rings)
    if len({i['code'] for i in result.values()}) != 97:
        raise ValueError('Unexpected number of Ortsteile')
    return result


if __name__ == "__main__":
    rows = json.loads(Path(sys.argv[1]).read_text(encoding="utf8")) if len(sys.argv)>1 else overpass.query_overpass(
        '[out:json][timeout:90];'+QUERY)['elements']
    (ROOT/'data/berlin.json').write_text(json.dumps(build(rows),ensure_ascii=False,separators=(',',':')),encoding='utf8')
