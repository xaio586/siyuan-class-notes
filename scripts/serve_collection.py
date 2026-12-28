"""Serve reviewed lesson folders and stream session media, without saving video."""
import os,json,socket,ssl,time,urllib.request,urllib.error
from http.client import HTTPException
from pathlib import Path
from school_catalog import player_origin
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
ROOT=Path(os.environ['SIYUAN_OUTPUT']).resolve()
MEDIA=json.loads(os.environ.get('SIYUAN_MEDIA','{}'))

def media_issue(error):
 if isinstance(error,urllib.error.HTTPError):
  code=error.code
  if code in (401,403):return f'媒体请求被拒绝（HTTP {code}），请从批处理页重新连接本节回放',False
  if code in (404,410):return f'学校返回的媒体地址不可用（HTTP {code}），请重新连接本节回放',False
  return f'学校媒体请求返回 HTTP {code}',code in (502,503,504)
 reason=getattr(error,'reason',error)
 if isinstance(reason,ssl.SSLError):return '本机与媒体站点的 HTTPS 安全连接失败，请检查证书和系统时间',False
 if isinstance(reason,socket.gaierror):return '本机无法解析媒体站点的域名，请检查校园网络或 DNS',False
 if isinstance(reason,TimeoutError):return '本机连接媒体站点超时，请检查校园网络或系统代理',True
 if isinstance(reason,(OSError,HTTPException)):return '本机到媒体站点的连接中断，请检查校园网络或系统代理',True
 return '本机无法请求学校返回的媒体地址',False

class Handler(SimpleHTTPRequestHandler):
 media_errors={}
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
  worker=self.headers.get('User-Agent')=='SiyuanClassWorker'
  key=tuple(parts[1:])
  for attempt in range(2):
   try:
    src=urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=30)
    break
   except (OSError,HTTPException,ValueError) as exc:
    message,retry=media_issue(exc)
    if isinstance(exc,urllib.error.HTTPError):exc.close()
    if retry and not attempt:
     time.sleep(.5)
     continue
    if worker:self.media_errors[key]=message
    return self.send_error(502,'School media request failed')
  try:
   with src:
    if src.headers.get_content_type()=='text/html':
     if worker:self.media_errors[key]='学校返回了网页，未返回媒体文件，请重新连接本节回放'
     return self.send_error(502,'Expected school media')
    self.send_response(src.status)
    for h in ('Content-Type','Content-Length','Content-Range','Accept-Ranges'):
     if src.headers.get(h):self.send_header(h,src.headers[h])
    self.send_header('Cache-Control','no-store');self.end_headers()
    while True:
     try:chunk=src.read(256*1024)
     except (OSError,HTTPException):
      if worker:self.media_errors[key]='媒体数据传输中断，请检查校园网络或系统代理'
      self.close_connection=True
      return
     if not chunk:break
     self.wfile.write(chunk)
  except OSError:self.close_connection=True
if __name__=='__main__':
 port=int(os.environ.get('SIYUAN_PORT','18766'))
 print(f'http://127.0.0.1:{port}/dsp-six.html',flush=True)
 ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
