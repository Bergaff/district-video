"""One map per invocation. Persistent local receipts for one Windows publisher."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import requests

from lib import props, registry

ROOT = Path(__file__).resolve().parents[1]
ENV = os.environ


def run(*args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def select(items, tags, platform, requested=None):
    for item in items:
        key = item["id"]
        if not re.fullmatch(r"rel_[0-9]+", key) or (requested and key != requested):
            continue
        prefix = f"maps/{platform}/{key}/"
        if prefix + "sent" in tags:
            continue
        if prefix + "pending" in tags:
            raise SystemExit(f"Проверьте отправку {key} вручную (pending)")
        return key
    if requested:
        raise SystemExit("Район неизвестен или уже опубликован")


def render(key):
    subprocess.run([sys.executable, "scripts/render_one.py", "--id", key,
                    "--format", "map", "--skip-fetch", "--restore-missing"], cwd=ROOT, check=True)
    data = props.load_props(key)
    district = data["district"]
    digest = props.compute_hash(data)
    record = next(r for r in reversed(registry.renders(registry.load(), key))
                  if r.get("format") == "map" and r["dataHash"] == digest)
    video = ROOT / record["file"]
    if not video.is_file():
        raise SystemExit(f"Нет MP4. Восстановите: python scripts/render_one.py --id {key} --format map --force")
    verify(video)
    title = f'{district["name"]} на карте Москвы #Shorts'
    caption = (f"{title}\n\nКакое место здесь вы бы посоветовали?\n"
               "© OpenStreetMap contributors https://www.openstreetmap.org/copyright")
    video.with_suffix(".txt").write_text(caption, encoding="utf8")
    return video, title, caption


def verify(video):
    stream = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_streams", "-of", "json", str(video)))["streams"][0]
    if (stream["codec_name"], stream["width"], stream["height"], stream["nb_frames"],
            stream["avg_frame_rate"]) != ("h264", 1080, 1920, "240", "30/1"):
        raise SystemExit("Неверный формат видео")


def send(platform, video, title, caption, token):
    with video.open("rb") as file:
        if platform == "telegram":
            result = requests.post(f"https://api.telegram.org/bot{token}/sendVideo",
                                   data={"chat_id": ENV["TG_CHAT_ID"], "caption": caption,
                                         "supports_streaming": "true"},
                                   files={"video": (video.name, file, "video/mp4")},
                                   timeout=180, allow_redirects=False)
            result.raise_for_status()
            return result.json()["result"]["message_id"]
        metadata = {"snippet": {"title": title, "description": caption, "categoryId": "19"},
                    "status": {"privacyStatus": ENV.get("YT_PRIVACY") or "private"}}
        start = requests.post("https://www.googleapis.com/upload/youtube/v3/videos",
                              params={"uploadType": "resumable", "part": "snippet,status"},
                              headers={"Authorization": f"Bearer {token}",
                                       "X-Upload-Content-Type": "video/mp4"},
                              json=metadata, timeout=30)
        start.raise_for_status()
        result = requests.put(start.headers["Location"], data=file,
                              headers={"Content-Type": "video/mp4"}, timeout=180)
        result.raise_for_status()
        return result.json()["id"]


def credentials(platform):
    if platform == "telegram":
        if ENV.get("TG_CHAT_ID") and ENV.get("TG_BOT_TOKEN"):
            return ENV["TG_BOT_TOKEN"]
        raise SystemExit("Задайте TG_CHAT_ID и TG_BOT_TOKEN")
    if ENV.get("YT_PRIVACY") not in (None, "", "private", "unlisted", "public"):
        raise SystemExit("Проверьте YT_PRIVACY")
    data = {k: ENV.get("YT_" + k.upper()) for k in ("client_id", "client_secret", "refresh_token")}
    if not all(data.values()):
        raise SystemExit("Нет параметров OAuth YouTube")
    response = requests.post("https://oauth2.googleapis.com/token",
                             data=dict(data, grant_type="refresh_token"), timeout=30)
    response.raise_for_status()
    return response.json()["access_token"]


STATE = ROOT / ".publish"


def mark(tag, message):
    path = STATE / tag
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as file:
        file.write(message)


def main():
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--id")
    target.add_argument("--next", action="store_true")
    parser.add_argument("--platform", choices=["telegram", "youtube"], default="telegram")
    parser.add_argument("--send", action="store_true")
    args = parser.parse_args()
    items = json.loads((ROOT / "data/catalog/districts.json").read_text(encoding="utf8"))["items"]
    tags = {p.relative_to(STATE).as_posix() for p in STATE.glob("maps/*/*/*")}
    if args.id and not args.send:
        tags = set()
    key = select(items, tags, args.platform, args.id)
    if not key:
        print("Очередь пуста")
        return
    if args.send:
        if not args.id and not args.next:
            parser.error("Для отправки укажите --id rel_... или --next")
        try:
            token = credentials(args.platform)
        except (requests.RequestException, KeyError) as error:
            raise SystemExit(f"Ошибка авторизации ({type(error).__name__})") from None
    video, title, caption = render(key)
    print(caption)
    if not args.send:
        return
    if args.platform == "telegram" and video.stat().st_size > 50_000_000:
        raise SystemExit("Видео превышает 50 МБ")
    prefix = f"maps/{args.platform}/{key}/"
    try:
        mark(prefix + "pending", video.name)
        receipt = send(args.platform, video, title, caption, token)
    except (requests.RequestException, KeyError) as error:
        raise SystemExit(f"Ошибка API ({type(error).__name__}). Проверьте канал и .publish.") from None
    mark(prefix + "sent", f"Remote ID {receipt}")
    print(f"Загружено: {receipt}")


if __name__ == "__main__":
    main()
