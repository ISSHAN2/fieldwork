"""Start/open or safely stop this local platform. No installation or OS task changes."""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'studio-data'
BASE='http://127.0.0.1:8210'


def get(path):
    with urllib.request.urlopen(BASE+path,timeout=3) as response:return json.load(response)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stop',action='store_true')
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    live=False
    try:
        health=get('/api/health')
        if health.get('app_id')!='fieldwork_local_marketing_v1':raise SystemExit('Port 8210 belongs to another application; nothing changed.')
        live=True
    except urllib.error.HTTPError:raise SystemExit('Port 8210 is occupied by another service; nothing changed.')
    except OSError:pass
    if args.stop:
        if not live:print('Marketing Studio is not running.');return
        state=get('/api/state')
        request=urllib.request.Request(BASE+'/api/shutdown',data=b'{}',headers={'Content-Type':'application/json','Origin':BASE,'X-Studio-Token':state['token']})
        try:
            with urllib.request.urlopen(request,timeout=5) as response:json.load(response)
        except urllib.error.HTTPError as error:
            raise SystemExit(json.load(error).get('error','Could not stop safely')) from None
        print('Stopped Marketing Studio. Saved work is preserved.');return
    if not live:
        DATA.mkdir(exist_ok=True)
        with (DATA/'server.log').open('ab') as log:
            process=subprocess.Popen([sys.executable,'-B',str(ROOT/'studio.py')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        (DATA/'service.json').write_text(json.dumps({'pid':process.pid,'url':BASE,'command':[sys.executable,'-B',str(ROOT/'studio.py')]},indent=2),encoding='utf-8')
        for _ in range(30):
            if process.poll() is not None:raise SystemExit('Startup failed. See studio-data/server.log')
            try:
                if get('/api/health').get('app_id')=='fieldwork_local_marketing_v1':live=True;break
            except OSError:pass
            time.sleep(.5)
        if not live:raise SystemExit('Studio is still starting; see studio-data/server.log before starting another copy.')
    print('Marketing Studio: '+BASE)
    print('Daily jobs run while the local server is running and the laptop is awake. Closing the browser does not stop the server.')
    if not args.no_browser:webbrowser.open(BASE)


if __name__=='__main__':main()
