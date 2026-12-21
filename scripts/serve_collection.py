"""Serve reviewed lesson folders and stream session media, without saving video."""
import os,json,urllib.request,urllib.error
from pathlib import Path
from school_catalog import player_origin
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
ROOT=Path(os.environ['SIYUAN_OUTPUT']).resolve()
MEDIA=json.loads(os.environ.get('SIYUAN_MEDIA','{}'))
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
 def log_message(self,*a):pass
 def do_GET(self):
  if not self.path.startswith('/media/'):return super().do_GET()
  parts=self.path.split('?',1)[0].strip('/').split('/')
  if len(parts)!=3:return self.send_error(404)
  url=MEDIA.get(parts[1],{}).get(parts[2])
  if not url:return self.send_error(404)
  headers={'Referer':player_origin(url),'User-Agent':'Mozilla/5.0'}
  if self.headers.get('Range'):headers['Range']=self.headers['Range']
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=30) as src:
    self.send_response(src.status)
    for h in ('Content-Type','Content-Length','Content-Range','Accept-Ranges'):
     if src.headers.get(h):self.send_header(h,src.headers[h])
    self.send_header('Cache-Control','no-store');self.end_headers()
    while True:
     chunk=src.read(256*1024)
     if not chunk:break
     self.wfile.write(chunk)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception:self.send_error(502,'Session media unavailable')
if __name__=='__main__':
 port=int(os.environ.get('SIYUAN_PORT','18766'))
 print(f'http://127.0.0.1:{port}/dsp-six.html',flush=True)
 ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
