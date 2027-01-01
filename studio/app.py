"""Loopback-only UI for the local render pipeline."""
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import random
import shutil
import subprocess
import sys
import threading
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TOKEN = secrets.token_urlsafe(24)
LOCK = threading.Lock()
LOG = deque(maxlen=80)
STATE = dict(busy=False, message="Готов к работе", error=False, video=None)
sys.path.insert(0, str(ROOT / "scripts"))
import social
import channels
import accounts
import reels
CHANNEL_LOCK = threading.Lock()
COVER_LOCK = threading.Lock()

FORMATS = {"social", "phone", "vertical", "map"}
MARKS = social.LOCAL / "shown.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def catalog():
    return social.places()


def history():
    reg = social.registry.load()
    shown = social.read(MARKS, {})
    result = {}
    for key in set(reg) | set(shown):
        renders = social.registry.renders(reg, key)
        result[key] = dict(shown=shown.get(key), count=len(renders),
                           last=max((r.get("renderedAt", "") for r in renders), default=""))
    for sent in (ROOT / ".publish/maps").glob("*/*/sent"):
        result.setdefault(sent.parent.name, {})["uploaded"] = True
    for account in channels.ledger().values():
        for key in account.get('posts',{}):
            result.setdefault(key,{})["uploaded"] = True
    return result


def style(data):
    result = {"music": data.get("music", True) is True}
    if "language" in data:
        if data["language"] not in ("en","de"):
            raise ValueError
        result["language"]=data["language"]
    for key,limit in [('dotPercent',100),('dotSize',12)]:
        value=data.get(key,65 if key=='dotPercent' else 5)
        if type(value)!=int or not (0 if key=='dotPercent' else 1)<=value<=limit:
            raise ValueError
        result[key]=value
    for key,options in [('track',social.TRACKS),('theme',social.THEMES),('pattern',social.PATTERNS)]:
        value=data.get(key,'')
        if not isinstance(value,str) or (value and value not in options):
            raise ValueError
        result[key]=value
    return result


def validated(data):
    limits = {"reviews": 300000, "summary": 112, "load": 39, "source": 160}
    fields = style(data)
    for key, limit in limits.items():
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError
        fields[key] = value.strip() if key == "reviews" else " ".join(value.split())
    if fields["load"] and not fields["source"]:
        raise ValueError("Укажите источник загруженности")
    fields["schema"] = 2
    if data["profile"] != "auto" and data["profile"] not in social.portrait.PROFILES:
        raise ValueError
    fields["profile"] = data["profile"]
    fields["auto"] = data.get("auto") is True
    fields["counts"] = {}
    for name, value in data["counts"].items():
        if name not in social.portrait.LABELS:
            raise ValueError
        if type(value) != int or not 0 <= value <= (100 if name.endswith("%") else 99999):
            raise ValueError
        fields["counts"][name] = value
    return fields


def videos():
    return sorted((p.name for p in OUT.glob("*.mp4") if p.is_file() and not p.is_symlink() and not p.name.endswith(".partial.mp4")),
                  key=lambda name: (OUT / name).stat().st_mtime, reverse=True)


def render(key, fmt):
    if not shutil.which("npx") or not shutil.which("node"):
        raise RuntimeError("Не найден Node.js. Проверьте runtime/node и npm.")
    if not (ROOT / "remotion/node_modules/.bin/remotion").exists() and not (
            ROOT / "remotion/node_modules/.bin/remotion.cmd").exists():
        raise RuntimeError("Нет Remotion. Проверьте установку windows/setup.bat.")
    cmd = [sys.executable, "-u", "scripts/render_one.py", "--id", key,
           "--format", fmt, "--restore-missing", "--skip-fetch"]
    if fmt == "social":
        cmd = [sys.executable, "-u", "scripts/social.py", key]
    with subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace") as proc:
        for line in proc.stdout:
            if line.strip():
                with LOCK:
                    LOG.append(line.strip()[:500])
        if proc.wait():
            raise RuntimeError("Не удалось создать видео. Откройте журнал ниже.")
    if fmt == "social":
        name = Path(LOG[-1]).name
    else:
        digest = read(f"data/props/{key}.json")["meta"]["dataHash"]
        record = next(r for r in reversed(read("data/registry.json")[key]["renders"])
                      if social.registry.matches_video(r, digest, fmt))
        name = Path(record["file"]).name
    if name not in videos():
        raise RuntimeError("Видео отсутствует в output.")
    return name


def shuffled_tracks():
    rng = random.SystemRandom()
    last = None
    while True:
        cycle = list(social.TRACKS)
        rng.shuffle(cycle)
        if len(cycle)>1 and cycle[0]==last:
            cycle[0],cycle[1]=cycle[1],cycle[0]
        yield from cycle
        last = cycle[-1]


def batch(keys, fmt, items, options):
    playlist = shuffled_tracks()
    failed=[]
    name=None
    for n,key in enumerate(keys,1):
        with LOCK:
            STATE.update(message=f'{n}/{len(keys)} · {items[key]["name"]}')
        try:
            if options is not None:
                saved=social.details(key)
                social.switch_language(saved,options.get("language",social.default_language(items[key])))
                saved.update(options)
                if options.get("music") and not options.get("track"):
                    saved["track"]=next(playlist)
                social.save(social.LOCAL/(key+'.json'),saved)
            name=render(key,fmt)
        except Exception as exc:
            with LOCK:
                failed.append(items[key]["name"])
                LOG.append(str(exc))
    with LOCK:
        msg=f"Готово {len(keys)-len(failed)} из {len(keys)}"
        if failed:
            msg+=' · Ошибки: '+', '.join(failed)
        STATE.update(video=name,message=msg,busy=False,error=bool(failed))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, mime="application/json", code=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def valid(self):
        return self.headers.get("Host") == self.server.address

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        if self.path in {f"/{key}.mp3" for key in social.TRACKS}:
            path = ROOT/"remotion/public"/self.path[1:]
            if not path.exists():
                return self.send_error(404)
            return self.reply(path.read_bytes(), "audio/mpeg")
        if self.path == "/":
            page = (ROOT / "studio/index.html").read_text(encoding="utf8")
            return self.reply(page.replace("__TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
        if self.headers.get("X-Studio") != TOKEN:
            return self.send_error(403)
        if self.path == "/profiles":
            return self.reply(dict(tracks=social.TRACKS,labels=social.portrait.LABELS, profiles=social.portrait.PROFILES))
        if self.path == "/catalog":
            return self.reply(list(self.server.items.values()))
        if self.path == "/history":
            return self.reply(history())
        if self.path == "/state":
            with LOCK:
                return self.reply(dict(STATE, log=list(LOG), files=[] if STATE["busy"] else videos()))
        self.send_error(404)

    def do_POST(self):
        if not self.valid() or self.headers.get("X-Studio") != TOKEN:
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 2000000:
                raise ValueError
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError
            if self.path == "/accounts":
                try:
                    with CHANNEL_LOCK:
                        result = accounts.action(data,self.server.items)
                    return self.reply(result)
                except accounts.AccountError as exc:
                    return self.reply(str(exc),code=400)
                except (KeyError,ValueError,TypeError):
                    return self.reply("Проверьте выбранное видео, профиль и ссылку на публикацию.",code=400)
            if self.path == "/reels":
                try:
                    with CHANNEL_LOCK:
                        result = reels.publish(data,self.server.items)
                    return self.reply(result)
                except reels.PublishError as exc:
                    return self.reply(str(exc),code=400)
                except Exception:
                    return self.reply("Проверьте доступ Instagram Login, разрешения на публикацию и поддержку загрузки файла.",code=400)
            if self.path == "/channels":
                try:
                    with CHANNEL_LOCK:
                        result=channels.action(data,self.server.items)
                    return self.reply(result)
                except Exception:
                    return self.reply("Проверьте ссылку, дубли, настройки и доступ API. Данные не обновлены.",code=400)
            if self.path == "/cover":
                if data["file"] not in videos():
                    raise ValueError
                video=OUT/data["file"]
                with COVER_LOCK:
                    path=video.with_suffix(".jpg")
                    if path.is_symlink():
                        raise ValueError
                    if not path.is_file() or not path.stat().st_size:
                        if STATE["busy"]:
                            return self.reply("Дождитесь окончания рендера.",code=409)
                        key=next((k for k,v in social.registry.load().items()
                                  if any(r["file"]=="output/"+video.name for r in v.get("renders",[]))),None)
                        if key not in self.server.items:
                            return self.reply("Видео отсутствует в реестре районов.",code=404)
                        item=self.server.items[key]
                        props=social.make_props(item,{"theme":social.details(key).get("theme")})
                        try:
                            path=social.ensure_cover(video,props)
                        except (OSError,subprocess.CalledProcessError):
                            return self.reply("Не удалось создать обложку. Проверьте установку Remotion.",code=500)
                    return self.reply(path.read_bytes(),"image/jpeg")
            if self.path == "/caption":
                if data["file"] not in videos():
                    raise ValueError
                path=(OUT/data["file"]).with_suffix(".txt")
                return self.reply(path.read_text(encoding="utf8") if path.exists() and not path.is_symlink() else "Нет описания")
            if self.path == "/locate":
                if data["file"] not in videos() or os.name!="nt":
                    raise ValueError
                subprocess.Popen([str(Path(os.environ["SystemRoot"])/"explorer.exe"), "/select,", str(OUT/data["file"])])
                return self.reply(True)
            if self.path == "/open":
                name = data.get("file")
                if name is not None and name not in videos():
                    raise ValueError
                path = OUT / name if name else OUT
                os.startfile(str(path))
                return self.reply(True)
            key = data["id"]
            item = self.server.items[key]
            if self.path == "/details":
                try:
                    language=data.get("language",social.default_language(item))
                    settings=social.switch_language(social.details(key),language)
                    p = social.make_props(item, {"language":language})
                except ValueError as exc:
                    return self.reply(str(exc),code=400)
                return self.reply(dict(settings, autoTrack=social.auto_track(key), slides=p["slides"], autoTheme=p["theme"], autoPattern=p["pattern"], average=p["average"]))
            if self.path == "/counts":
                try:
                    return self.reply(social.counts(key))
                except Exception:
                    return self.reply("Данные временно недоступны. Можно заполнить числа вручную.", code=503)
            if self.path == "/summary":
                return self.reply(social.summarize(data["reviews"],data.get("language","en")))
            if self.path == "/shown":
                with LOCK:
                    marks = social.read(MARKS, {})
                    if data["shown"]:
                        marks[key] = social.datetime.now(social.timezone.utc).isoformat()
                    else:
                        marks.pop(key, None)
                    social.save(MARKS, marks)
                return self.reply(True)
            if self.path == "/save":
                with LOCK:
                    if STATE["busy"]:
                        return self.reply("Дождитесь рендера", code=409)
                    fields=validated(data)
                    previous=social.switch_language(social.details(key),fields.get("language","en"))
                    fields["texts"]=previous.get("texts",{})
                    social.save(social.LOCAL / (key + ".json"), fields)
                return self.reply(True)
            if self.path != "/render":
                raise ValueError
            fmt = data["format"]
            if fmt != "social" and item["city"] != "Москва":
                raise ValueError
            if fmt not in FORMATS or (item["category"] == "point" and fmt == "phone"):
                raise ValueError
            with LOCK:
                if STATE["busy"]:
                    return self.reply("Рендер уже запущен", code=409)
                keys=[key]
                options=None
                if data.get("batch"):
                    if fmt!="social" or not isinstance(data["batch"],list):
                        raise ValueError
                    used=history()
                    keys=[k for k in dict.fromkeys(data["batch"]) if k not in used]
                    if not keys or any(k not in self.server.items for k in keys):
                        return self.reply("Нет новых районов для рендера",code=409)
                    options=style(data)
                elif key in history() and not data.get("repeat"):
                    return self.reply("Район уже в истории. Подтвердите повтор.", code=409)
                LOG.clear()
                STATE.update(busy=True, video=None, error=False, message="Создаём видео · " + item["name"])
                threading.Thread(target=batch, args=(keys, fmt,self.server.items,options)).start()
            self.reply(True)
        except (ValueError, KeyError, TypeError):
            self.reply("Проверьте выбранный объект и формат", code=400)
        except (OSError, AttributeError):
            self.reply("Откройте файл вручную в папке output", code=500)


def main():
    OUT.mkdir(exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.address = f"127.0.0.1:{server.server_port}"
        server.items = catalog()
        url = "http://" + server.address + "/"
        print("District Video ·", url, "\nОставьте окно открытым до завершения работы.")
        webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()
