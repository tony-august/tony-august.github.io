"""One-time private upload of the course HTML and illustrations from a site archive."""
import base64
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen
from zipfile import ZipFile
from mail_worker import post

if __name__=="__main__":
    with ZipFile(Path(sys.argv[1])) as z:
        page=z.read('index.html').decode()
        images={Path(n).name:base64.b64encode(z.read(n)).decode() for n in z.namelist() if n.startswith('assets/') and n.endswith('.webp')}
    data=json.dumps({'html':page,'images':images},ensure_ascii=False,separators=(',',':')).encode()
    url=post('upload',{})['url']
    request=Request(url,data=data,method='PUT',headers={'Content-Type':'application/json','x-upsert':'false'})
    with urlopen(request,timeout=180) as result: print('Private course uploaded:',result.status,len(images),'images')
