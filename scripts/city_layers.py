"""Rebuild local video layers from matched boundary and venue snapshots."""
from collections import Counter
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
    'Dining': {
        'amenity': {'cafe','restaurant','fast_food','food_court','ice_cream','bar','pub','biergarten'},
    },
    'Education': {
        'amenity': {'school','kindergarten','university','college','library','language_school',
                    'music_school','driving_school','dancing_school','cooking_school','prep_school',
                    'training','childcare','arts_school'},
    },
    'Healthcare': {
        'amenity': {'hospital','pharmacy','clinic','doctors','dentist'},
        'healthcare': {'hospital','pharmacy','clinic','doctor','dentist','physiotherapist',
                       'psychotherapist','laboratory','midwife','speech_therapist',
                       'occupational_therapist','podiatrist','rehabilitation','blood_donation',
                       'audiologist','optometrist','counselling','centre','nurse','dialysis','hospice','birthing_centre','sample_collection'},
    },
    'Groceries': {
        'shop': {'supermarket','convenience','greengrocer','bakery','butcher','deli','seafood',
                 'cheese','pastry','confectionery','chocolate','dairy','farm','frozen_food',
                 'health_food','food','organic','pasta','spices','tea','coffee','beverages',
                 'nuts','rice'},
    },
    'Sports': {
        'leisure': {'sports_centre','fitness_centre','swimming_pool','pitch','gym','stadium',
                    'sports_hall','track','ice_rink','bowling_alley','golf_course','horse_riding',
                    'miniature_golf','swimming_area','climbing_adventure','disc_golf_course'},
        'amenity': {'dojo','gym'},
        'club': {'sport'},
    },
}


def classify(tags):
    if (tags.get('access') in ('private','no') or tags.get('opening_hours') in ('closed','off')
            or tags.get('status') in ('closed','abandoned','disused')
            or any(tags.get(k) == 'yes' for k in ('disused','abandoned','construction'))):
        return None
    for title, rules in GROUPS.items():
        for key, allowed in rules.items():
            value = tags.get(key)
            if value in allowed:
                return title, value
    return None


def venues(rows):
    """Use one category per feature. Suppress likely duplicate mappings, not neighbours."""
    from math import cos, radians
    seen = {}
    locations = set()
    for x,y,kind,tags in rows:
        group = classify(tags)
        if group is None:
            continue
        title, subtype = group
        name = ' '.join(tags.get('name','').casefold().split())
        pos = title, name, round(x,7), round(y,7)
        if pos in locations:
            continue
        if name:
            nearby = seen.setdefault((title,name),[])
            street = tags.get('addr:street')
            number = tags.get('addr:housenumber')
            duplicate = False
            for lon,lat,other,road,house in nearby:
                if street and road and street != road or number and house and number != house:
                    continue
                limit = 20 if kind != other else 4
                if ((x-lon)*cos(radians(y)))**2 + (y-lat)**2 < (limit/111320)**2:
                    duplicate = True
                    break
            if duplicate:
                continue
            nearby.append((x,y,kind,street,number))
        locations.add(pos)
        yield x,y,title,subtype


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
    raw=read(Path(src))
    snapshot=read(Path(src).with_suffix('.venues.json'))
    if snapshot['date'] != raw['date']:
        raise ValueError(f'Venues and boundaries have different snapshot dates for {city}')
    points=list(venues(snapshot['rows']))
    del snapshot
    tree=sh.STRtree(sh.points([[x,y] for x,y,_,_ in points]))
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
        for title in GROUPS:
            pts=[]
            counts=Counter()
            for i in indices:
                x,y,t,subtype=points[i]
                if t==title:
                    counts[subtype]+=1
                    pts.append([round(x,6),round(y,6)])
            random.Random(key+title).shuffle(pts)
            group.append(dict(title=title,count=len(pts),points=pts,breakdown=dict(counts.most_common()),date=raw["date"][:10]))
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
