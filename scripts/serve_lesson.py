"""Portable single-lesson server, compatible with the existing video-update extension."""
import argparse,json,os,secrets,sys
from pathlib import Path
from urllib.parse import urlparse,unquote
from http.server import ThreadingHTTPServer
import service_update

class ClassroomServer(ThreadingHTTPServer):
 # On Windows two listeners using SO_REUSEADDR can bind the same port.
 allow_reuse_address = os.name != 'nt'

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,help='Parent directory containing lesson ID folders');p.add_argument('--lesson');p.add_argument('--batch',action='store_true');p.add_argument('--model',default='auto',help='auto, local model path, or none for materials only');p.add_argument('--deps')
 p.add_argument('--check',action='store_true',help='Check installation and queue without writing or listening')
 p.add_argument('--replace-idle',action='store_true',help='Migrate only a verified idle batch service from this package and output directory')
 a=p.parse_args()
 root=Path(a.root).resolve()
 if not a.batch and (not a.lesson or not a.lesson.isdigit() or not (root/a.lesson/'index.html').exists()):p.error('Lesson ID must identify an existing lesson folder, or use --batch')
 os.environ['SIYUAN_OUTPUT']=str(root)
 from serve_collection import Handler as Base,MEDIA
 for route in ('teacher','computer'):
  if os.environ.get('SIYUAN_'+route.upper()):MEDIA.setdefault(a.lesson,{})[route]=os.environ['SIYUAN_'+route.upper()]
 token=secrets.token_urlsafe(32);origin=service_update.ORIGIN;host=urlparse(origin).netloc
 from batch_queue import BatchQueue
 from reader_library import entries,reader_html,with_video_zoom
 version=service_update.ServiceVersion(root,a.batch)
 if a.check:
  (Path(__file__).resolve().parents[1]/'assets'/'batch.html').read_text(encoding='utf8')
  reader_html()
  saved=root/'batch-queue.json'
  if saved.exists():
   rows=json.loads(saved.read_text(encoding='utf8'))
   if not isinstance(rows,list) or any(not isinstance(r,dict) or 'state' not in r for r in rows):
    p.error('无法读取原课堂队列')
  return
 if a.replace_idle and not a.batch:p.error('--replace-idle 仅适用于批处理')
 class Handler(Base):
  def reply(self,code,data):
   b=json.dumps(data).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def reply_html(self,b):
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def do_GET(self):
   if self.headers.get('Host')!=host:return self.send_error(403)
   if self.path=='/api/session':return self.reply(200,{'token':token})
   if self.path=='/api/batch':return self.reply(200,dict(queue.snapshot(),service=version.info()))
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
   if self.headers.get('Host')!=host or self.headers.get('Origin')!=origin or self.headers.get('X-Session')!=token:return self.send_error(403)
   if self.path not in ('/api/media','/api/batch','/api/service/reload'):return self.send_error(404)
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<32768:raise ValueError()
    d=json.loads(self.rfile.read(size))
    with queue.lock:
     if version.restarting:raise service_update.UpdateError('服务正在更新，请稍后重试。')
     if self.path=='/api/service/reload':
      if d!={}:return self.reply(400,{'error':'更新请求不接受外部参数。'})
      version.request_reload(queue)
      result={'restarting':True}
     elif self.path=='/api/batch':
      if d.get('action')=='courses':result=queue.add_courses(d['courses'])
      elif d.get('action')=='add':result=queue.add(d['sources'],d.get('titles') if isinstance(d.get('titles'),dict) else None)
      else:result=queue.action(d['action'],str(d['lesson']))
     else:
      ident=str(d['lesson']);valid={}
      if not ident.isdigit() or not (root/ident/'lesson.json').is_file():raise ValueError()
      for route,url in d['media'].items():
       u=urlparse(url)
       if route not in ('teacher','computer') or u.scheme!='https' or not u.hostname or not u.hostname.endswith('.xjtu.edu.cn') or u.username or u.password or u.port not in (None,443):raise ValueError()
       valid[route]=url
      if not valid:raise ValueError()
      MEDIA.setdefault(ident,{}).update(valid);result={'routes':list(valid)}
    try:self.reply(200,result)
    finally:
     if self.path=='/api/service/reload':self.server.shutdown()
   except service_update.UpdateError as e:return self.reply(409,{'error':str(e)})
   except ValueError as e:
    return self.reply(400,{'error':str(e) if self.path=='/api/batch' else 'Invalid media'})
   except (KeyError,TypeError,AttributeError):return self.reply(400,{'error':'Invalid media'})

 # Binding must precede BatchQueue: recovery resets interrupted jobs and writes
 # the queue, which must never happen when a second launcher loses the port.
 try:
  http=ClassroomServer(service_update.ADDRESS,Handler)
 except OSError as error:
  if error.errno not in (48,98,10048,10013):raise
  try:
   if a.batch and a.replace_idle:
    if not service_update.apply_update(root):return
    http=ClassroomServer(service_update.ADDRESS,Handler)
   else:
    data=service_update.inspect_service()
    report=service_update.describe(data)
    if a.batch and data and report['state']=='current' and data['service']['output']==service_update.path_key(root):
     print('课堂服务已在运行，直接打开 '+origin+'/batch.html',flush=True)
     return
    p.exit(1,'18768 端口已占用，未改动原队列。'+(report['message'] if report['state']!='current' else '请核对原输出目录及服务类型。')+'\n')
  except (OSError,service_update.UpdateError) as exc:p.exit(1,str(exc)+'\n')
 with http:
  queue=BatchQueue(root,MEDIA,None if a.model=="none" else a.model,a.deps,media_errors=Handler.media_errors);queue.start()
  print(origin+('/batch.html' if a.batch else '/'+a.lesson+'/index.html'),flush=True)
  http.serve_forever()
 if version.restarting:
  service_update.restart([arg for arg in sys.argv[1:] if arg!='--replace-idle'])
if __name__=='__main__':main()
