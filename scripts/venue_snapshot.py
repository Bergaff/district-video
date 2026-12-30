"""Offline video POI extraction from the same PBF as extract_snapshot.py."""
import json
from pathlib import Path
import sys

KEYS = ('amenity', 'healthcare', 'shop', 'leisure', 'club')


def extract(src, out):
    import osmium
    import shapely as sh
    factory = osmium.geom.WKBFactory()
    stream = osmium.FileProcessor(src).with_areas().with_filter(osmium.filter.KeyFilter(*KEYS))
    rows = []
    for obj in stream:
        if obj.is_relation():
            continue
        if obj.is_node():
            x, y = obj.location.lon, obj.location.lat
            kind = 'n'
        elif obj.is_area():
            # A closed way also appears as an area. Use its area representation only.
            try:
                shape = sh.from_wkb(factory.create_multipolygon(obj))
            except (RuntimeError, osmium.InvalidLocationError):
                continue
            if shape.is_empty:
                continue
            p = shape.representative_point()
            x, y = p.x, p.y
            kind = 'w' if obj.from_way() else 'r'
        else:
            if obj.is_closed():
                continue
            coords = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
            if len(coords) < 2:
                continue
            p = sh.LineString(coords).interpolate(.5, normalized=True)
            x, y, kind = p.x, p.y, 'w'
        tags = dict(obj.tags)
        keep = {k: tags[k] for k in (*KEYS,'access','name','addr:housenumber','addr:street',
                                      'disused','abandoned','construction','status','opening_hours') if k in tags}
        rows.append((x, y, kind, keep))
    with osmium.io.Reader(src) as reader:
        date = reader.header().get('osmosis_replication_timestamp')
    Path(out).write_text(json.dumps(dict(date=date, rows=rows),ensure_ascii=False),encoding='utf8')
    print(src, len(rows), flush=True)


if __name__ == '__main__':
    extract(*sys.argv[1:])
