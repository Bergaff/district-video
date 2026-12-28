"""Run on prepared snapshots from extract_snapshot.py. No network or paid services."""
from collections import Counter
import json
import math
from pathlib import Path
import sys
import shapely as sh
from lib.portrait import classify, scores
from lib.geo import geojson_area_km2
from social import ROOT, places, read, save

TYPES = read(ROOT/'data/portrait-types.json')
CENTERS = {'Париж':(2.3522,48.8566),'Мадрид':(-3.7038,40.4168),'Берлин':(13.40495,52.5200),'Вена':(16.3738,48.2082),'Москва':(37.6173,55.7558)}
LABELS = {'cafe':'Кафе','restaurant':'Рестораны','bar':'Бары','boutique':'Бутики','park':'Парки',
    'pharmacy':'Аптеки','supermarket':'Продукты','convenience':'Продукты','school':'Школы',
    'kindergarten':'Детсады','university':'Вузы','library':'Библиотеки','playground':'Площадки',
    'sports_centre':'Спорт','fitness_centre':'Спорт','bank':'Банки','hotel':'Отели','museum':'Музеи',
    'nightclub':'Клубы','theatre':'Театры','gallery':'Галереи','mall':'Торговые центры',
    'car_repair':'Сервисы','pub':'Бары'}


def tally(tags):
    category, counts = Counter(), Counter()
    total = 0
    for t in tags:
        kind = next((t[k] for k in ('amenity','shop','leisure','tourism','office') if k in t),None)
        if kind or t.get('railway') in ('station','tram_stop','subway_entrance') or t.get('highway')=='bus_stop':
            total += 1
            if kind in TYPES:
                category[TYPES[kind]] += 1
        if kind in LABELS:
            counts[LABELS[kind]] += 1
        for label, match in [('Остановки',t.get('public_transport')=='platform'),
                ('Станции',t.get('railway')=='station'),('Офисы','office' in t),
                ('Магазины',t.get('shop') not in (None,'vacant','no')),
                ('Склады',t.get('building')=='warehouse'),('Производства',t.get('man_made')=='works'),
                ('Памятники',t.get('historic') in ('memorial','monument','archaeological_site','castle','ruins'))]:
            if match:
                counts[label]+=1
    return counts,category,total


def build(city, path):
    raw = read(path)
    bbox = sh.box(*raw["bounds"])
    points = raw['points']
    tree = sh.STRtree(sh.points([[x,y] for x,y,_ in points]))
    land = raw['surfaces']
    areas = sh.STRtree(sh.from_wkb([g for _,g in land]))
    result = {}
    for key, item in places().items():
        if item['city'] != city or not item['polygon']:
            continue
        boundary = raw['boundaries'].get(key[4:]) if key.startswith('rel_') else None
        if boundary:
            g = sh.from_wkb(boundary[1])
        elif city == 'Москва':
            g = sh.geometry.shape(read(ROOT/f'data/geo/{key}.geojson')['features'][0]['geometry'])
        else:
            g = sh.Polygon(item['polygon']).buffer(0)
        if not bbox.covers(g) or g.is_empty:
            print('Outside extract:',item['name'])
            continue
        area = geojson_area_km2(g)
        if not area:
            continue
        c,cats,total = tally(points[i][2] for i in tree.query(g,predicate='contains'))
        idx = areas.query(g,predicate='intersects')
        def pct(kinds):
            matches = [i for i in idx if land[i][0] in kinds]
            if not matches:
                return 0
            clipped = sh.intersection(areas.geometries.take(matches),g)
            return round(sh.union_all(clipped).area/g.area*100)
        for label, types in [('Промзоны, %',{'industrial'}),('Зелень, %',{'park','forest','wood','garden','grassland','recreation_ground'}),
                             ('Вода, %',{'water'})]:
            c[label] = pct(types)
        residential = pct({'residential'})
        lon,lat = CENTERS[city]
        dx = (g.centroid.x-lon)*math.cos(math.radians(lat))
        dist = math.hypot(dx,g.centroid.y-lat)*111.32
        result[key] = dict(counts={k:v for k,v in c.items() if v}, scores=scores(cats,total,g.bounds),
            tags=classify(c,area,dist,residential,g.covers(sh.Point(lon,lat))),date=raw['date'][:10],total=total,
            categories=cats,bounds=list(g.bounds),residential=residential,distance=round(dist,2))
    print(city,len(result),Counter(i['tags'][0][0] for i in result.values()))
    return result


if __name__ == '__main__':
    city, src, target = sys.argv[1:]
    save(Path(target),build(city,Path(src)))
