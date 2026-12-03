"""Portable single-lesson server, compatible with the existing video-update extension."""
import argparse,json,os,secrets
from pathlib import Path
from urllib.parse import urlparse,unquote
from http.server import ThreadingHTTPServer

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,help='Parent directory containing lesson ID folders');p.add_argument('--lesson',required=True);a=p.parse_args()
 root=Path(a.root).resolve()
 if not a.lesson.isdigit() or not (root/a.lesson/'index.html').exists():p.error('Lesson ID must identify an existing lesson folder')
 os.environ['SIYUAN_OUTPUT']=str(root)
 from serve_collection import Handler as Base,MEDIA
 for route in ('teacher','computer'):
  if os.environ.get('SIYUAN_'+route.upper()):MEDIA.setdefault(a.lesson,{})[route]=os.environ['SIYUAN_'+route.upper()]
 token=secrets.token_urlsafe(32);origin='http://127.0.0.1:18768'
 class Handler(Base):
  def reply(self,code,data):
   b=json.dumps(data).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def do_GET(self):
   if self.headers.get('Host')!='127.0.0.1:18768':return self.send_error(403)
   if self.path=='/api/session':return self.reply(200,{'token':token})
   if self.path.split('?')[0] in ('/','/workbench.html'):
    self.send_response(302);self.send_header('Location','/'+a.lesson+'/index.html');self.end_headers();return
   path=unquote(urlparse(self.path).path);parts=Path(path.lstrip('/')).parts
   if path.startswith('/media/'):return super().do_GET()
   if not (len(parts)>=2 and parts[0].isdigit() and '..' not in parts and Path(path).suffix.lower() in ('.html','.png','.jpg','.jpeg','.json','.mp3','.ogg','.pdf','.pptx')):return self.send_error(404)
   return super().do_GET()
  def do_POST(self):
   if self.headers.get('Host')!='127.0.0.1:18768' or self.headers.get('Origin')!=origin or self.headers.get('X-Session')!=token:return self.send_error(403)
   if self.path!='/api/media':return self.send_error(404)
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<32768:raise ValueError()
    d=json.loads(self.rfile.read(size));id=str(d['lesson']);valid={}
    if not id.isdigit() or not (root/id/'lesson.json').is_file():raise ValueError()
    for route,url in d['media'].items():
     u=urlparse(url)
     if route not in ('teacher','computer') or u.scheme!='https' or not u.hostname or not u.hostname.endswith('.xjtu.edu.cn') or u.username or u.password or u.port not in (None,443):raise ValueError()
     valid[route]=url
    if not valid:raise ValueError()
    MEDIA.setdefault(id,{}).update(valid);return self.reply(200,{'routes':list(valid)})
   except (ValueError,KeyError,TypeError,AttributeError):return self.reply(400,{'error':'Invalid media'})
 print(origin+'/'+a.lesson+'/index.html',flush=True);ThreadingHTTPServer(('127.0.0.1',18768),Handler).serve_forever()
if __name__=='__main__':main()
