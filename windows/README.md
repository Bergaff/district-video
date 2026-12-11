# Windows 10: локальный батник вместо облачных мощностей

Ограничения песочницы — 5 $/сутки на браузерные и контейнерные мощности.
Поэтому всё «тяжёлое» (Chromium + Remotion-рендер mp4) лучше гонять на своём
компьютере батником. Всё, что не упирается в лимит (данные, OSM, props,
реестр, линт), прекрасно живёт в CI/GitHub Actions бесплатно.

## Что нужно один раз поставить

1. **Node.js 20 LTS** — https://nodejs.org (галочку «Add to PATH»).
2. **Python 3.11** — https://python.org (галочка «Add python.exe to PATH»).
3. **Git for Windows** — https://git-scm.com.
4. (не обязательно) ffmpeg — только для ручной проверки mp4.

Проверка в cmd:

```bat
node -v
npm -v
python --version
git --version
```

## Один раз в папке проекта

```bat
windows\setup.bat
```

Скрипт поставит python-зависимости, `npm ci` в `remotion/` и скачает
Chromium для Remotion (`npx remotion browser ensure`) — дальше всё работает
офлайн.

## Рендер одного района

```bat
windows\render_one.bat Тверской
windows\render_one.bat rel_1257786 --force
windows\render_one.bat Хамовники --commit
```

Внутри — `python scripts\render_one.py`. Пайплайн сам скачает/провалидирует
геометрию, соберёт props, отрендерит `output\<slug>_v<n>.mp4` и запишет реестр.
Если данные не изменились — напишет `skip: no changes` и не будет рендерить
второй раз.

## Обновить каталог и посмотреть статусы

```bat
windows\build_catalog.bat
```

## Где что лежит

| Что | Куда |
| --- | --- |
| Отрендеренные mp4 | `output\` (в git не попадают) |
| props для Remotion | `data\props\<id>.json` |
| Реестр версий | `data\registry.json` |
| Геометрия (OSM) | `data\geo\<id>.geojson` |

## Частые проблемы

* **`npx remotion render` пишет «Could not download Chrome Headless Shell»** —
  сеть/прокси. Выполните `cd remotion && npx remotion browser ensure` при
  доступном интернете один раз, либо укажите свой Chromium:
  `setx REMOTION_BROWSER_EXECUTABLE "C:\Program Files\Google\Chrome\Application\chrome.exe"`.
* **Кириллица в консоли кракозябрами** — используйте Windows Terminal или
  `chcp 65001` перед запуском (батник делает это сам).
* **Долго рендерит** — это 240 кадров 1080×1920; на 4 ядрах ~1–2 минуты.
  Меньше кадров для проверки: добавьте `--frame=` через `npx remotion still`.
