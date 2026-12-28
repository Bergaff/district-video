"""Local account queues. Browser profiles stay under the project directory."""
import os
from pathlib import Path
import re
import subprocess
import uuid

import channels
import social


class AccountError(Exception):
    pass


def launch(profile, platform):
    if not re.fullmatch(r'[a-f0-9]{32}',profile):
        raise AccountError('Неверный профиль')
    directory=social.LOCAL/'browser'/profile
    directory.mkdir(parents=True,exist_ok=True)
    url={'instagram':'https://www.instagram.com/', 'tiktok':'https://www.tiktok.com/tiktokstudio/upload'}[platform]
    for app in ('Microsoft/Edge/Application/msedge.exe','Google/Chrome/Application/chrome.exe'):
        for root in ('PROGRAMFILES(X86)','PROGRAMFILES','LOCALAPPDATA'):
            if not os.environ.get(root):
                continue
            exe=Path(os.environ[root])/app
            if exe.is_file():
                subprocess.Popen([str(exe),'--user-data-dir='+str(directory.resolve()),'--no-first-run',
                                  '--no-default-browser-check','--new-window',url])
                return
    raise AccountError('На Windows требуется установленный Edge или Chrome.')


def videos(country,items):
    files={}
    for key,record in social.registry.load().items():
        if items.get(key,{}).get('country')!=country:
            continue
        for row in record.get('renders',[]):
            path=social.ROOT/row['file']
            if (row.get('format')=='social' and path.parent==social.ROOT/'output'
                    and path.suffix=='.mp4' and path.is_file() and not path.is_symlink()):
                files[path.name]=key
    return files


def action(data,items):
    country=data['country']
    code=channels.CODES[country]
    db=channels.ledger()
    op=data['op']
    files=videos(country,items)
    def local(k):
        return k.startswith(code+'-') and k in db and db[k].get('profile')
    if op=='create':
        name=data['name'].strip().lstrip('@')
        platform=data['platform']
        if not re.fullmatch(r'[A-Za-z0-9_.]{1,30}',name) or platform not in ('instagram','tiktok'):
            raise AccountError('Введите логин без ссылки, например cityportrait.de')
        prefix=code+'-'+platform
        if any(k.startswith(prefix) and a.get('login','').lower()==name.lower() for k,a in db.items()):
            raise AccountError('Такой профиль уже есть')
        account=db.setdefault(prefix,{'posts':{}})
        if account.get('profile') or (account.get('name') and account['name'].lstrip('@').lower()!=name.lower()):
            account=db[prefix+'-'+uuid.uuid4().hex]={'posts':{}}
        account.update(login=name,name=name,profile=uuid.uuid4().hex,queue={})
        social.save(channels.DB,db)
    elif op=='assign':
        selected=data['accounts']
        if not selected or not data['files']:
            raise AccountError('Отметьте аккаунты и ролики')
        added=0
        for k in selected:
            if not local(k):
                raise AccountError('Смените профиль')
            a=db[k]
            for file in data['files']:
                key=files[file]
                if key not in a['posts'] and key not in a['queue']:
                    a['queue'][key]=file
                    added+=1
        if not added:
            raise AccountError('Эти районы уже назначены или опубликованы. Для смены версии снимите назначение.')
        social.save(channels.DB,db)
    elif op!='read':
        k=data['account']
        if not local(k):
            raise AccountError('Выберите профиль этой страны')
        a=db[k]
        if op=='launch':
            launch(a['profile'],k.split('-')[1])
        elif op=='remove':
            del a['queue'][data['id']]
            social.save(channels.DB,db)
        elif op=='posted':
            if data['id'] not in a['queue']:
                raise AccountError('Ролик уже снят с очереди')
            channels.action(dict(data,op='post',platform=k.split('-')[1]),items)
            db=channels.ledger()
        else:
            raise ValueError
    return dict(files=files,accounts={k:dict(login=a['login'],platform=k.split('-')[1],queue=a['queue'],
                  posts=a['posts']) for k,a in db.items() if local(k)})
