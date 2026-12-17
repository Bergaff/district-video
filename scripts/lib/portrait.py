"""District infrastructure score from portrait/worker/analysis.ts d2db6c6 (OSM mode)."""
from math import cos, floor, radians

PROFILES = {
    'central': ('Центральный', ['Бары','Кафе','Рестораны','Бутики','Музеи','Отели']),
    'residential': ('Жилой', ['Парки','Аптеки','Продукты','Школы']),
    'green': ('Зелёный', ['Зелень, %','Парки','Площадки','Спорт']),
    'industrial': ('Промышленный', ['Промзоны, %','Склады','Производства','Сервисы']),
    'business': ('Деловой', ['Офисы','Банки','Кафе','Рестораны']),
    'historic': ('Исторический', ['Памятники','Музеи','Галереи','Театры']),
    'tourist': ('Туристический', ['Отели','Музеи','Рестораны','Кафе']),
    'student': ('Студенческий', ['Вузы','Библиотеки','Кафе','Спорт']),
    'family': ('Семейный', ['Школы','Детсады','Площадки','Парки']),
    'water': ('У воды', ['Вода, %','Парки','Спорт','Кафе']),
    'retail': ('Торговый', ['Магазины','Торговые центры','Бутики','Продукты']),
    'nightlife': ('Ночная жизнь', ['Бары','Клубы','Рестораны','Кафе']),
    'mixed': ('Смешанный', ['Продукты','Кафе','Аптеки','Спорт','Парки','Школы']),
}
TRANSIT = ['Остановки','Станции']
LABELS = list(dict.fromkeys(k for _, labels in PROFILES.values() for k in labels)) + TRANSIT


def scores(cats, total, bounds):
    if not total:
        return {}
    west,south,east,north = bounds
    area = max(.01, abs(north-south)*111.32*abs(east-west)*(111.32*cos(radians((south+north)/2))))
    def scale(x):
        return min(100, floor(x+.5))
    density = scale(total/area/150*100)
    food = scale(cats.get("Еда",0)/total*280)
    health = scale(cats.get("Здоровье",0)/area/5*100)
    sport = scale(cats.get("Спорт",0)/area/3*100)
    education = scale(cats.get("Образование",0)/area/2*100)
    shopping = scale(cats.get("Шопинг",0)/total*220)
    fun = scale(cats.get("Досуг",0)/area/3*100)
    diversity = scale(len([k for k,v in cats.items() if v])/10*100)
    overall = scale(density*.15+food*.15+health*.15+sport*.1+education*.1+shopping*.15+diversity*.15)
    return {'Индекс':overall,'Плотность':density,'Еда':food,'Здоровье':health,'Спорт':sport,
            'Образование':education,'Шопинг':shopping,'Досуг':fun,'Разнообразие':diversity}


def classify(c, area, distance, residential, contains_center=False):
    """Transparent heuristics, not municipal land-use designations."""
    a = max(area,.5)
    tags = []
    def add(key, reason):
        tags.append([key,reason])
    if contains_center:
        add('central','В границах находится центр города')
    elif distance < 3:
        add("central",f"До центра {distance:.1f} км")
    for key,label,limit in [('industrial','Промзоны, %',18),('green','Зелень, %',30),('water','Вода, %',12)]:
        if c.get(label,0)>=limit:
            add(key,f"{label.split(',')[0]} — {c[label]}% площади")
    for key,label,limit,minimum in [('student','Вузы',1,2),('nightlife','Бары',10,12),
            ('tourist','Отели',5,7),('historic','Памятники',18,18),('business','Офисы',20,20),
            ('retail','Магазины',55,50),('family','Площадки',6,8)]:
        n = c.get(label,0)
        if n >= max(minimum,limit*a) and (key!='family' or c.get("Школы",0)>=2):
            add(key,f"{label} — {n}, на км² {n/area:.1f}")
    if residential >= 25:
        add('residential',f"Жилая застройка — {residential}% площади")
    return tags or [['mixed','Нет преобладающего признака']]
