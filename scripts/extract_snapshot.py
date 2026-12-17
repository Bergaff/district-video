"""Offline preprocessing only. pip install osmium. Input: a complete OSM PBF."""
import json
import sys
from pathlib import Path

import osmium
import shapely as sh

KEYS = ('amenity','shop','leisure','tourism','office','railway','highway','public_transport',
        'landuse','natural','admin_level','historic','industry','man_made','building','waterway')
AREAS = {'landuse': {'industrial','residential','commercial','retail','forest','recreation_ground'},
         'natural': {'wood','water','grassland','wetland'}, 'leisure': {'park','nature_reserve','garden'}}


def extract(src, out):
    factory = osmium.geom.WKBFactory()
    points, surfaces, boundaries = [], [], {}
    stream = osmium.FileProcessor(src).with_areas().with_filter(osmium.filter.KeyFilter(*KEYS))
    for e in stream:
        if e.is_relation():
            continue
        tags = dict(e.tags)
        if e.is_area():
            admin = tags.get("boundary") == "administrative" and tags.get("admin_level") in ("9", "10")
            use = next((tags[k] for k, v in AREAS.items() if tags.get(k) in v), None)
            if not admin and not use:
                continue
            try:
                geom = sh.from_wkb(factory.create_multipolygon(e))
            except (RuntimeError, osmium.InvalidLocationError):
                continue
            if not geom.is_valid:
                geom = geom.buffer(0)
            if geom.is_empty:
                continue
            if admin and not e.from_way():
                boundaries[e.orig_id()] = [tags,geom.wkb_hex]
            if use:
                surfaces.append((use,geom.wkb_hex))
            continue
        if tags.get('highway') != 'bus_stop':
            tags.pop('highway',None)
        if tags.get('railway') not in ('station','tram_stop','subway_entrance','halt'):
            tags.pop('railway',None)
        if tags.get('building') not in ('industrial','warehouse','office'):
            tags.pop('building',None)
        if tags.get('man_made') != 'works':
            tags.pop('man_made',None)
        subset = {k:tags[k] for k in KEYS if k in tags and k not in ('natural','admin_level','waterway','landuse')}
        if not subset:
            continue
        if e.is_node():
            x,y = e.location.lon,e.location.lat
        else:
            coords = [(n.lon,n.lat) for n in e.nodes if n.location.valid()]
            if not coords:
                continue
            xs,ys = zip(*coords)
            x,y = (min(xs)+max(xs))/2,(min(ys)+max(ys))/2
        points.append([x,y,subset])
    with osmium.io.Reader(src) as reader:
        box = reader.header().box()
        bounds = [box.bottom_left.lon,box.bottom_left.lat,box.top_right.lon,box.top_right.lat]
        date = reader.header().get('osmosis_replication_timestamp')
    print(src,date,len(points),len(surfaces),len(boundaries))
    Path(out).write_text(json.dumps(dict(points=points,surfaces=surfaces,boundaries=boundaries,
                                         date=date,bounds=bounds)), encoding='utf8')


if __name__ == '__main__':
    extract(*sys.argv[1:])
