"""Portable single-lesson server, compatible with the existing video-update extension."""
import argparse,json,os,secrets
from pathlib import Path
from urllib.parse import urlparse,unquote
from http.server import ThreadingHTTPServer

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,help='Parent directory containing lesson ID folders');p.add_argument('--lesson');p.add_argument('--batch',action='store_true');p.add_argument('--model',default='auto',help='auto, local model path, or none for materials only');p.add_argument('--deps');a=p.parse_args()
 root=Path(a.root).resolve()
 if not a.batch and (not a.lesson or not a.lesson.isdigit() or not (root/a.lesson/'index.html').exists()):p.error('Lesson ID must identify an existing lesson folder, or use --batch')
 os.environ['SIYUAN_OUTPUT']=str(root)
 from serve_collection import Handler as Base,MEDIA
 for route in ('teacher','computer'):
  if os.environ.get('SIYUAN_'+route.upper()):MEDIA.setdefault(a.lesson,{})[route]=os.environ['SIYUAN_'+route.upper()]
 token=secrets.token_urlsafe(32);origin='http://127.0.0.1:18768'
 from batch_queue import BatchQueue
 from reader_library import entries,reader_html,with_video_zoom
 queue=BatchQueue(root,MEDIA,None if a.model=="none" else a.model,a.deps);queue.start()
 class Handler(Base):
  def reply(self,code,data):
   b=json.dumps(data).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def reply_html(self,b):
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def do_GET(self):
   if self.headers.get('Host')!='127.0.0.1:18768':return self.send_error(403)
   if self.path=='/api/session':return self.reply(200,{'token':token})
   if self.path=='/api/batch':return self.reply(200,queue.snapshot())
   if self.path=='/library.html':
    self.send_response(302);self.send_header('Location','/0/library.html');self.end_headers();return
   # Serve the index without replacing files that may be open on Windows.
   page=self.path.split('?',1)[0]
   if page=='/0/library.json':return self.reply(200,entries(root))
   if page in ('/batch.html','/0/library.html'):
    b=reader_html() if page=='/0/library.html' else (Path(__file__).resolve().parents[1]/'assets'/'batch.html').read_bytes()
    return self.reply_html(b)
   if self.path.split('?')[0] in ('/','/workbench.html'):
    self.send_response(302);self.send_header('Location','/batch.html' if a.batch else '/'+a.lesson+'/index.html');self.end_headers();return
   path=unquote(urlparse(self.path).path);parts=Path(path.lstrip('/')).parts
   if path.startswith('/media/'):return super().do_GET()
   if not (len(parts)>=2 and parts[0].isdigit() and '..' not in parts and Path(path).suffix.lower() in ('.html','.png','.jpg','.jpeg','.json','.mp3','.ogg','.pdf','.pptx')):return self.send_error(404)
   if len(parts)==2 and parts[1]=='index.html':
    file=root/parts[0]/'index.html'
    if file.resolve()!=file or not file.is_file():return self.send_error(404)
    raw=file.read_bytes()
    if b'id="classroom-zoom"' not in raw and b'id="video-refresh-script"' in raw:
     raw=with_video_zoom(raw.decode('utf8')).encode('utf8')
    return self.reply_html(raw)
   return super().do_GET()
  def do_POST(self):
   if self.headers.get('Host')!='127.0.0.1:18768' or self.headers.get('Origin')!=origin or self.headers.get('X-Session')!=token:return self.send_error(403)
   if self.path not in ('/api/media','/api/batch'):return self.send_error(404)
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<32768:raise ValueError()
    d=json.loads(self.rfile.read(size))
    if self.path=='/api/batch':
     try:
      if d.get('action')=='courses':return self.reply(200,queue.add_courses(d['courses']))
      if d.get('action')=='add':return self.reply(200,queue.add(d['sources'],d.get('titles') if isinstance(d.get('titles'),dict) else None))
      return self.reply(200,queue.action(d['action'],str(d['lesson'])))
     except ValueError as e:return self.reply(400,{'error':str(e)})
    id=str(d['lesson']);valid={}
    if not id.isdigit() or not (root/id/'lesson.json').is_file():raise ValueError()
    for route,url in d['media'].items():
     u=urlparse(url)
     if route not in ('teacher','computer') or u.scheme!='https' or not u.hostname or not u.hostname.endswith('.xjtu.edu.cn') or u.username or u.password or u.port not in (None,443):raise ValueError()
     valid[route]=url
    if not valid:raise ValueError()
    MEDIA.setdefault(id,{}).update(valid);return self.reply(200,{'routes':list(valid)})
   except (ValueError,KeyError,TypeError,AttributeError):return self.reply(400,{'error':'Invalid media'})
 print(origin+('/batch.html' if a.batch else '/'+a.lesson+'/index.html'),flush=True);ThreadingHTTPServer(('127.0.0.1',18768),Handler).serve_forever()
if __name__=='__main__':main()
