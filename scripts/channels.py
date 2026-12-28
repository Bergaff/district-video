"""Local account ledger and optional API imports."""
from datetime import datetime, timezone
from urllib.parse import urlparse
import re
import os

import requests
import social

DB = social.LOCAL / "channels.json"
CODES = {"Германия":"DE","Франция":"FR","Испания":"ES","Австрия":"AT","Россия":"RU"}


def ledger():
    return social.read(DB, {})


REQUEST = re.compile(
    r"\b(next|please|show|explore|bitte|nächste\w*|zeigt?|prochain\w*|svp|"
    r"siguiente|próxim\w*|por favor|покаж\w*|следующ\w*|пожалуйста)\b", re.I)


def rank(comments, names, requests_only=False):
    totals = {}
    for entry in comments:
        likes, sep, body = entry.partition('|')
        if not sep or not likes.strip().isdigit():
            continue
        for name in names:
            if requests_only and not (REQUEST.search(body) or body.strip(' !?.').casefold()==name.casefold()):
                continue
            if re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',body,re.I):
                n, votes = totals.get(name,(0,0))
                totals[name] = (n+1,votes+int(likes))
    return sorted(totals.items(),key=lambda x:(-x[1][1],-x[1][0],x[0]))


def report(account, items, country):
    places = {x["name"] for x in items.values() if x["country"]==country}
    comments = account.get("comments","").splitlines()
    ranked = rank(comments,places)
    asked = rank(comments,places,True)
    lines = [country+' · '+account.get('name',''), 'Статус вручную · '+account.get('status','Не проверен'),
             'Подписчики · '+str(account.get('followers') or '—'),
             'Просмотры · '+str(account.get('views') or '—'),
             'Комментарии · '+str(account.get('commentCount') or '—'),
             'Записано публикаций · '+str(len(account.get('posts',{}))),
             'Вероятные просьбы · комментарии / лайки']
    lines.extend([f'{name} · {n} / {likes}' for name,(n,likes) in asked[:10]] or ['—'])
    lines.append('Все упоминания · комментарии / лайки')
    return '\n'.join(lines+[f'{name} · {n} / {likes}' for name,(n,likes) in ranked[:20]])


def secret(key):
    return os.environ.get(key) or social.read(social.LOCAL / "connections.json",{}).get(key)


def sync(platform, code):
    token = os.environ.get(platform.upper()+'_'+code+'_TOKEN')
    if not token:
        raise ValueError
    headers={'Authorization':'Bearer '+token}
    if platform=='tiktok':
        url='https://open.tiktokapis.com/v2/'
        info=requests.get(url+'user/info/',params={'fields':'display_name,follower_count'},headers=headers,timeout=15).json()['data']['user']
        rows=requests.post(url+'video/list/',params={'fields':'id,view_count,comment_count'},
                           json={'max_count':20},headers=headers,timeout=15).json()['data']['videos']
        return dict(name=info['display_name'],followers=str(info['follower_count']),
                    views=str(sum(r['view_count'] for r in rows)),commentCount=str(sum(r['comment_count'] for r in rows)))
    url='https://graph.instagram.com/v23.0/'
    def get(path,fields):
        response=requests.get(url+path,params=fields,headers=headers,timeout=15)
        response.raise_for_status()
        return response.json()
    info=get('me',dict(fields='username,followers_count'))
    rows=get('me/media',dict(fields='id,comments_count,media_type',limit=10))['data']
    comments=[]
    views=[]
    for row in rows:
        if row['media_type']=='VIDEO':
            try:
                views.append(get(row['id']+'/insights',dict(metric='views'))['data'][0]['values'][0]['value'])
            except (requests.RequestException,KeyError,IndexError):
                views.append(None)
        if row['comments_count']:
            data=get(row['id']+'/comments',dict(fields='text,like_count',limit=50))['data']
            comments.extend(str(c['like_count'])+' | '+c['text'].replace('\n',' ') for c in data)
    return dict(name=info['username'],followers=str(info['followers_count']),
                views=str(sum(views)) if views and None not in views else '',
                commentCount=str(sum(r['comments_count'] for r in rows)),comments='\n'.join(comments))


def telegram(text):
    token=secret('TG_BOT_TOKEN')
    chat=secret('TG_CHAT_ID')
    if not token or not chat:
        raise ValueError
    r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':text},timeout=15)
    if not r.json().get('ok'):
        raise ValueError


def action(data,items):
    country, platform=data['country'],data['platform']
    code=CODES[country]
    if platform not in ('instagram','tiktok'):
        raise ValueError
    db=ledger()
    prefix=code+'-'+platform
    selected=data.get('account') or prefix
    if selected!=prefix and (not selected.startswith(prefix+'-') or selected not in db):
        raise ValueError
    account=db.setdefault(selected,{'posts':{}})
    if selected!=prefix and data['op']=='sync':
        raise ValueError
    op=data['op']
    if op=='save':
        for k in ('name','status','followers','views','commentCount','comments'):
            v=data.get(k,'')
            if not isinstance(v,str) or len(v)>(200000 if k=='comments' else 120):
                raise ValueError
            account[k]=v
    elif op=='post':
        key=data['id']
        url=data['url'].strip()
        parsed=urlparse(url)
        if parsed.scheme!='https' or parsed.hostname not in (platform+'.com','www.'+platform+'.com') or not parsed.path.strip('/'):
            raise ValueError
        if not re.fullmatch(r'/(?:reels?|p)/[A-Za-z0-9_-]+/?' if platform=='instagram' else r'/@[^/]+/video/[0-9]+/?',parsed.path):
            raise ValueError
        url='https://www.'+platform+'.com'+parsed.path.rstrip('/').replace('/reels/','/reel/')
        if items[key]['country']!=country or key in account['posts'] or any(p['url']==url for other in db.values() for p in other['posts'].values()):
            raise ValueError
        account.get('pending',{}).pop(key,None)
        file=account.get('queue',{}).pop(key,None)
        account['posts'][key]=dict(url=url,date=datetime.now(timezone.utc).isoformat(),file=file)
    elif op=='sync':
        account.update(sync(platform,code))
    elif op=='telegram':
        telegram(platform+'\n'+report(account,items,country))
    elif op!='read':
        raise ValueError
    if op in ('save','post','sync'):
        social.save(DB,db)
    return dict(account=account,report=report(account,items,country))
