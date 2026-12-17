"""Loopback-only UI for the local render pipeline."""
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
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
FORMATS = {"map", "phone", "vertical"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def catalog():
    result = {}
    for group in ("districts", "micros"):
        for item in read(f"data/catalog/{group}.json")["items"]:
            if item["status"] in ("geometry_ok", "rendered") and item["category"] != "excluded":
                result[item["id"]] = {k: item.get(k) for k in
                                      ("id", "name", "category", "okrug", "areaKm2", "center")}
                path = ROOT / "data/props" / (item["id"] + ".json")
                result[item["id"]]["polygon"] = (
                    read(path)["district"]["polygon"] if path.exists() else []
                )
    return result


def videos():
    return sorted((p.name for p in OUT.glob("*.mp4") if p.is_file() and not p.is_symlink()),
                  key=lambda name: (OUT / name).stat().st_mtime, reverse=True)


def render(key, fmt):
    try:
        if not shutil.which("npx") or not shutil.which("node"):
            raise RuntimeError("Не найден Node.js. Проверьте runtime/node и npm.")
        if not (ROOT / "remotion/node_modules/.bin/remotion").exists() and not (
                ROOT / "remotion/node_modules/.bin/remotion.cmd").exists():
            raise RuntimeError("Нет Remotion. Проверьте установку windows/setup.bat.")
        cmd = [sys.executable, "-u", "scripts/render_one.py", "--id", key,
               "--format", fmt, "--restore-missing", "--skip-fetch"]
        with subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf-8", errors="replace") as proc:
            for line in proc.stdout:
                if line.strip():
                    with LOCK:
                        LOG.append(line.strip()[:500])
            if proc.wait():
                raise RuntimeError("Не удалось создать видео. Откройте журнал ниже.")
        digest = read(f"data/props/{key}.json")["meta"]["dataHash"]
        record = next(r for r in reversed(read("data/registry.json")[key]["renders"])
                      if r.get("format", "vertical") == fmt and r["dataHash"] == digest)
        name = Path(record["file"]).name
        if name not in videos():
            raise RuntimeError("Видео отсутствует в output.")
        with LOCK:
            STATE.update(video=name, message="Видео готово", busy=False)
    except Exception as exc:
        with LOCK:
            STATE.update(error=True, busy=False, message=str(exc) or "Проверьте реестр и папку output.")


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
        if self.path == "/":
            page = (ROOT / "studio/index.html").read_text(encoding="utf8")
            return self.reply(page.replace("__TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
        if self.headers.get("X-Studio") != TOKEN:
            return self.send_error(403)
        if self.path == "/catalog":
            return self.reply(list(self.server.items.values()))
        if self.path == "/state":
            with LOCK:
                return self.reply(dict(STATE, log=list(LOG), files=[] if STATE["busy"] else videos()))
        self.send_error(404)

    def do_POST(self):
        if not self.valid() or self.headers.get("X-Studio") != TOKEN:
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 2048:
                raise ValueError
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError
            if self.path == "/open":
                name = data.get("file")
                if name is not None and name not in videos():
                    raise ValueError
                path = OUT / name if name else OUT
                os.startfile(str(path))
                return self.reply(True)
            if self.path != "/render":
                raise ValueError
            key, fmt = data["id"], data["format"]
            item = self.server.items[key]
            if fmt not in FORMATS or (item["category"] == "point" and fmt == "phone"):
                raise ValueError
            with LOCK:
                if STATE["busy"]:
                    return self.reply("Рендер уже запущен", code=409)
                LOG.clear()
                STATE.update(busy=True, video=None, error=False, message="Создаём видео · " + item["name"])
                threading.Thread(target=render, args=(key, fmt)).start()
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
