import type {DistrictProps} from './types';

// Keep source data and the Russian studio intact. Only localize the video.
const copy: Record<string,string> = {
  Париж:'Paris', Мадрид:'Madrid', Москва:'Moscow', Берлин:'Berlin', Вена:'Vienna', Округ:'Borough', Район:'District',
  Микрорайон:'Neighborhood', ЖК:'Residential complex', Точка:'Location',
  Центральный:'Central', Жилой:'Residential', Зелёный:'Green', Промышленный:'Industrial',
  Деловой:'Business', Исторический:'Historic', Туристический:'Tourist district',
  Студенческий:'Student district', Семейный:'Family-friendly', 'У воды':'Waterfront',
  Торговый:'Shopping district', 'Ночная жизнь':'Nightlife', Смешанный:'Mixed use',
  Бары:'Bars', Кафе:'Cafés', Рестораны:'Restaurants', Бутики:'Boutiques', Музеи:'Museums',
  Отели:'Hotels', Парки:'Parks', Аптеки:'Pharmacies', Продукты:'Grocery stores', Школы:'Schools',
  'Зелень, %':'Green space, %', Площадки:'Playgrounds', Спорт:'Sports',
  'Промзоны, %':'Industrial land, %', Склады:'Warehouses', Производства:'Factories',
  Сервисы:'Auto repair', Офисы:'Offices', Банки:'Banks', Памятники:'Monuments',
  Галереи:'Galleries', Театры:'Theaters', Вузы:'Universities', Библиотеки:'Libraries',
  Детсады:'Preschools', 'Вода, %':'Water, %', Магазины:'Shops', 'Торговые центры':'Malls',
  Клубы:'Nightclubs', Остановки:'Transit stops', Станции:'Stations',
  Северный:'Northern', Южный:'Southern', Восточный:'Eastern', Западный:'Western',
  'Северо-Восточный':'North-Eastern', 'Северо-Западный':'North-Western',
  'Юго-Восточный':'South-Eastern', 'Юго-Западный':'South-Western',
  Зеленоградский:'Zelenograd', Троицкий:'Troitsky', Новомосковский:'Novomoskovsky',
  Еда:'Food', Одежда:'Clothing', Красота:'Beauty', Гость:'Guest',
  '«Живу здесь третий год: всё в пешей доступности, вечером — тихо и зелено»':
    '“I’ve lived here for three years. Everything is walkable, and evenings are quiet.”',
  'Мария, 29 лет':'Maria, 29',
  'Плотность сервисов выше средней по ЦАО — на 18%':'18% more services per km² than the central district average',
  'Смотреть район на карте':'Explore the neighborhood',
  'Отзывы, инфраструктура и цены в одном месте':'Reviews, amenities and prices in one place',
  'Отзывы, инфраструктура и цены — в одном месте':'Reviews, amenities and prices in one place',
  'Открыть карту':'Open map',
  'Демо-район':'Sample district',
  '«Демо-отзыв: район удобный, до метро пять минут пешком»':'“The metro is a five-minute walk away.”',
  'ИИ-анализ: высокая плотность сервисов и зелёные дворы':'Local services and green courtyards',
  '«Тестовый отзыв о районе»':'“Sample neighborhood review”',
  'ИИ-анализ появится позже':'Area insights coming soon',
  'Тверской':'Tverskoy', 'Хамовники':'Khamovniki', 'Арбат':'Arbat',
};

const letters = Object.fromEntries(Array.from('абвгдеёжзийклмнопрстуфхцчшщъыьэюя').map((ch,i)=>
  [ch,'a b v g d e yo zh z i y k l m n o p r s t u f kh ts ch sh shch - y - e yu ya'.split(' ')[i].replace('-','')]));

export function english(text = ''): string {
  return copy[text] ?? text.replace(/[а-яё]/gi, c => {
    const value = letters[c.toLowerCase()];
    return c === c.toLowerCase() ? value : value.slice(0,1).toUpperCase()+value.slice(1);
  });
}

export function englishAd(p: DistrictProps): DistrictProps {
  return {
    ...p,
    district: {...p.district, name:english(p.district.name), okrug:english(p.district.okrug || '')},
    categories:p.categories.map(c=>({...c,name:english(c.name)})),
    review:english(p.review), reviewAuthor:english(p.reviewAuthor), aiHook:english(p.aiHook),
    cta:p.cta && {title:english(p.cta.title), subtitle:english(p.cta.subtitle), button:english(p.cta.button)},
  };
}
