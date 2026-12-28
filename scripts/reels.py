"""User-confirmed local MP4 uploads via Instagram Login. No browser secrets."""
from datetime import datetime, timezone
from urllib.parse import urlparse
import time

import requests

import channels
import social

GRAPH = 'https://graph.instagram.com/v23.0/'


class PublishError(Exception):
    pass


def graph(method, path, token, **fields):
    response = requests.request(method, GRAPH+path, headers={'Authorization':'Bearer '+token},
                                timeout=45, allow_redirects=False,
                                **({'params':fields} if method=='GET' else {'data':fields}))
    response.raise_for_status()
    return response.json()


def publish(data, items):
    key = data['id']
    country = items[key]['country']
    if data['country'] != country or data['platform'] != 'instagram':
        raise PublishError('Проверьте страну и площадку.')
    code = channels.CODES[country]
    db = channels.ledger()
    account = db.setdefault(code+'-instagram', {'posts':{}})
    if key in account['posts']:
        raise PublishError('Этот район уже есть в журнале Instagram.')
    if key in account.get('pending',{}):
        raise PublishError('Результат предыдущей попытки неизвестен. Проверьте Instagram и запишите ссылку вручную.')
    versions = [r for r in social.registry.renders(social.registry.load(),key) if r.get('format')=='social']
    if not versions:
        raise PublishError('Сначала создайте Reels для выбранного района.')
    video = social.ROOT / versions[-1]['file']
    txt = video.with_suffix('.txt')
    if (video.parent.resolve() != (social.ROOT/'output').resolve() or video.suffix!='.mp4'
            or any(f.is_symlink() or not f.is_file() for f in (video,txt))):
        raise PublishError('Последняя версия MP4 и её TXT должны находиться в output.')
    caption = txt.read_text(encoding='utf8')
    if not caption.strip() or len(caption)>2200:
        raise PublishError('Проверьте подпись в TXT. Допускается от 1 до 2200 символов.')
    token = channels.secret('INSTAGRAM_'+code+'_TOKEN')
    if not token:
        raise PublishError('Добавьте INSTAGRAM_'+code+'_TOKEN в .studio/connections.json.')
    me = graph('GET','me',token,fields='user_id,username')
    uid = str(me['user_id'])
    preview = dict(username=me['username'], uid=uid, file=video.name, caption=caption)
    if data['op']=='preview':
        return preview
    if data['op']!='publish' or preview!=data.get('confirmed'):
        raise PublishError('Данные изменились. Проверьте аккаунт и ролик ещё раз.')
    container = graph('POST',uid+'/media',token,media_type='REELS',upload_type='resumable',caption=caption)
    cid = str(container['id'])
    uri = container['uri']
    target = urlparse(uri)
    if target.scheme!='https' or target.netloc not in ('rupload.facebook.com','rupload.instagram.com'):
        raise PublishError('Instagram не вернул поддерживаемый адрес загрузки.')
    with video.open('rb') as handle:
        upload = requests.post(uri, data=handle, timeout=180, allow_redirects=False, headers={
            'Authorization':'OAuth '+token, 'offset':'0', 'file_size':str(video.stat().st_size),
            'Content-Type':'application/octet-stream'})
        upload.raise_for_status()
        if not upload.json().get('success'):
            raise PublishError('Instagram не принял файл.')
    for _ in range(5):
        status = graph('GET',cid,token,fields='status_code')['status_code']
        if status=='FINISHED':
            break
        if status!='IN_PROGRESS':
            raise PublishError('Instagram не обработал ролик. Проверьте формат и ограничения аккаунта.')
        time.sleep(60)
    else:
        raise PublishError('Обработка заняла более пяти минут. Запрос публикации не отправлен.')
    # Persist before the irreversible request. Never retry a lost response automatically.
    account.setdefault('pending',{})[key]=cid
    social.save(channels.DB,db)
    try:
        media = graph('POST',uid+'/media_publish',token,creation_id=cid)
        url = graph('GET',str(media['id']),token,fields='permalink')['permalink']
        if urlparse(url).hostname not in ('instagram.com','www.instagram.com') or not url.startswith('https://'):
            raise ValueError
        account.get('queue',{}).pop(key,None)
        account['posts'][key]=dict(url=url,date=datetime.now(timezone.utc).isoformat())
        del account['pending'][key]
        social.save(channels.DB,db)
        return dict(url=url)
    except Exception as exc:
        raise PublishError('Проверьте профиль Instagram перед повтором. Если ролик вышел, запишите ссылку вручную.') from exc
