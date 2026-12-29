"""Rebuild local category layers from extract_snapshot.py JSON files."""
from pathlib import Path
import sys
import json
import random
import shapely as sh
from lib import geo
from social import places, ROOT, read

MADRID = {349469,349470,349485,354080,354223,354377,354389,354410,354522,355666,355676,
          356760,356761,356771,356775,356879,356962,356983,356984,356998,1675818}
GROUPS = {
    'Dining':{'cafe','restaurant','fast_food','food_court','ice_cream'},
    'Education':{'school','kindergarten','university','college','library','language_school'},
    'Healthcare':{'hospital','pharmacy','clinic','doctors','dentist'},
    'Groceries':{'supermarket','convenience','greengrocer','bakery','butcher'},
    'Sports':{'sports_centre','fitness_centre','swimming_pool','pitch','gym','stadium'},
}


def west(src, city):
    rows = {}
    for key,(tags,wkb) in read(src)['boundaries'].items():
        if city=='Madrid' and int(key) not in MADRID:
            continue
        if city=='Paris' and not (tags.get('ref:INSEE','').startswith('751') and tags['admin_level']=='9'):
            continue
        g=sh.from_wkb(wkb)
        simplified,_=geo.simplify_to_target(g)
        rings=[[[round(x,6),round(y,6)] for x,y in r.coords]
               for p in sorted(geo._iter_polygons(simplified),key=lambda p:-p.area)
               for r in [p.exterior,*p.interiors]]
        name=tags['name'].removeprefix('Paris ')
        rows['rel_'+key]=dict(id='rel_'+key,name=name,category='district',slug=city.lower()+'_'+key,
            country='Франция' if city=='Paris' else 'Испания',city='Париж' if city=='Paris' else 'Мадрид',
            polygon=rings[0],rings=rings,center=geo.centroid_lonlat(g),areaKm2=geo.geojson_area_km2(g))
    return rows


def layers(src, city):
    raw=read(src)
    points=raw['points']
    tree=sh.STRtree(sh.points([[x,y] for x,y,_ in points]))
    result={}
    for key,item in places().items():
        if item['city']!=city or not item['polygon']:
            continue
        poly=sh.Polygon(item['polygon']).buffer(0)
        if not sh.box(*raw['bounds']).covers(poly):
            continue
        if key[4:] in raw['boundaries']:
            g=sh.from_wkb(raw['boundaries'][key[4:]][1])
        elif city=='Москва':
            g=sh.geometry.shape(read(ROOT/f'data/geo/{key}.geojson')['features'][0]['geometry'])
        else:
            g=poly
        group=[]
        indices=tree.query(g,predicate='contains')
        for title,types in GROUPS.items():
            pts=[]
            for i in indices:
                x,y,t=points[i]
                if (t.get('amenity') or t.get('shop') or t.get('leisure')) in types:
                    pts.append([round(x,6),round(y,6)])
            random.Random(key+title).shuffle(pts)
            group.append(dict(title=title,count=len(pts),points=pts))
        result[key]=group
    return result


if __name__=='__main__':
    folder=Path(sys.argv[1])
    rows={}
    for city in ('Madrid','Paris'):
        rows.update(west(folder/(city+'.json'),city))
        print(city,len(rows),flush=True)
    (ROOT/'data/west.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    for city,src in [('Москва','Moscow'),('Берлин','berlin'),('Вена','Wien'),('Мадрид','Madrid'),('Париж','Paris')]:
        for key,data in layers(folder/(src+'.json'),city).items():
            dest=ROOT/'data/layers'/f'{key}.json'
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(json.dumps(data,separators=(',',':')),encoding='utf8')
