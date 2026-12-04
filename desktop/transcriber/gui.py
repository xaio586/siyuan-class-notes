import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from browser import Browser, LoginRequired
from common import ROOT, DATA, VERSION, load_config, atomic_json, read_json, source_ids, redact
from exports import output_folder
from processes import Job, popen
from theme import apply_theme, COLORS

STATUS = {'pending':'待处理','running':'进行中','paused':'已暂停','failed':'失败','done':'已完成'}


class Application:
    def __init__(self, root):
        self.root = root
        root.title('思源学堂课堂转录助手')
        root.geometry('1180x840')
        root.minsize(1080, 780)
        self.config = load_config()
        self.browser = Browser(self.config)
        self.events = queue.Queue()
        self.tasks = read_json(DATA / 'queue.json', [])
        for task in self.tasks:
            if task['status'] == 'running': task['status'] = 'paused'
        self.courses, self.lessons, self.checked = read_json(DATA/'courses.json', []), [], set()
        self.running = False
        self.busy = False
        self.closing = False
        self.stop = threading.Event()
        self.job = None
        self.worker = None
        self.active_id = None
        self.last_phase = None
        self.phase_start = None
        self.phase_base = 0
        self.work_started = None
        self.current_progress = None
        self._style()
        self._build()
        self.course_box['values']=[x['title'] for x in self.courses]
        if self.courses:
            index=next((i for i,c in enumerate(self.courses) if c['id']==self.config.get('last_course')),0)
            self.course_box.current(index)
        self.course_box.bind('<<ComboboxSelected>>',lambda event:self.load_recordings())
        self.refresh_queue()
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.poll_timer = root.after(150, self.poll)
        self.startup_timer = None
        if not any(t['status']!='done' for t in self.tasks):
            if self.courses and self.config.get('last_course'):self.startup_timer=root.after(600,self.load_recordings)
            else:self.startup_timer=root.after(600,self.load_courses)

    def _style(self):
        self.style = apply_theme(self.root)

    def _build(self):
        shell = ttk.Frame(self.root)
        shell.pack(fill='both', expand=True)
        shell.columnconfigure(1, weight=1)
        shell.rowconfigure(0, weight=1)
        rail = ttk.Frame(shell, style='Rail.TFrame', padding=(18, 26), width=174)
        rail.grid(row=0, column=0, sticky='nsew')
        rail.grid_propagate(False)
        ttk.Label(rail, text='思源学堂', style='Brand.TLabel').pack(anchor='w')
        ttk.Label(rail, text='课堂转录助手', style='Rail.TLabel').pack(anchor='w', pady=(8, 24))
        ttk.Separator(rail).pack(fill='x', pady=(0, 18))
        ttk.Label(rail, text='  课堂转录', style='Nav.TLabel', padding=(8, 10)).pack(fill='x')
        ttk.Label(rail, text='选择回放\n批量转写\n保存全文', style='Rail.TLabel', justify='left', padding=(10, 18)).pack(anchor='w')
        bottom = ttk.Frame(rail, style='Rail.TFrame')
        bottom.pack(side='bottom', fill='x')
        ttk.Label(bottom, text='本地识别', style='RailTitle.TLabel').pack(anchor='w')
        ttk.Label(bottom, text='无需模型 API\n文字保存在本机', style='Rail.TLabel').pack(anchor='w', pady=(6, 18))
        ttk.Button(bottom, text='设置', command=self.settings).pack(fill='x')
        ttk.Label(bottom, text='桌面版  '+VERSION, style='Rail.TLabel').pack(anchor='w', pady=(12, 0))

        frame = ttk.Frame(shell, padding=(24, 22))
        frame.grid(row=0, column=1, sticky='nsew')
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=3)
        frame.rowconfigure(3, weight=2)
        ttk.Label(frame, text='把课堂，留成文字。', style='Title.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(frame, text='选择课程回放，开始本地转写。完整讲授顺序，四种格式保存。',
                  style='Muted.TLabel').grid(row=1, column=0, sticky='w', pady=(8, 18))

        catalog = ttk.Frame(frame, style='Panel.TFrame', padding=16)
        catalog.grid(row=2, column=0, sticky='nsew', pady=(0, 12))
        catalog.columnconfigure(0, weight=1)
        catalog.rowconfigure(3, weight=1)
        heading = ttk.Frame(catalog, style='Card.TFrame')
        heading.grid(row=0, column=0, sticky='ew', pady=(0, 12))
        ttk.Label(heading, text='01  选择课堂', style='Section.TLabel').pack(side='left')
        self.catalog_label = ttk.Label(heading, text='读取课程或粘贴回放链接', style='CardMuted.TLabel')
        self.catalog_label.pack(side='right')
        row = ttk.Frame(catalog, style='Card.TFrame')
        row.grid(row=1, column=0, sticky='ew')
        self.login_button = ttk.Button(row, text='登录 / 刷新', command=self.load_courses)
        self.login_button.pack(side='left')
        self.course_var = tk.StringVar()
        self.course_box = ttk.Combobox(row, textvariable=self.course_var, state='readonly', width=20)
        self.course_box.pack(side='left', padx=8, fill='x', expand=True)
        self.read_button = ttk.Button(row, text='读取回放', command=self.load_recordings)
        self.read_button.pack(side='left')
        self.paste_button = ttk.Button(row, text='粘贴链接', command=self.paste_source)
        self.paste_button.pack(side='left', padx=(8, 0))
        row = ttk.Frame(catalog, style='Card.TFrame')
        row.grid(row=2, column=0, sticky='ew', pady=(10, 8))
        ttk.Label(row, text='日期 / 关键词', style='CardMuted.TLabel').pack(side='left')
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add('write', lambda *_: self.refresh_lessons())
        ttk.Entry(row, textvariable=self.filter_var, width=22).pack(side='left', padx=8)
        ttk.Label(row, text='点击方框可多选', style='CardMuted.TLabel').pack(side='right')
        container = ttk.Frame(catalog, style='Card.TFrame')
        container.grid(row=3, column=0, sticky='nsew')
        self.lesson_tree = ttk.Treeview(container, columns=('check','date','time','title'), show='headings', height=4, selectmode='extended')
        for col, text, width in [('check','选择',48),('date','日期',102),('time','时间',64),('title','课堂回放',410)]:
            self.lesson_tree.heading(col,text=text)
            self.lesson_tree.column(col,width=width,minwidth=width if col!='title' else 160,stretch=col=='title')
        self.lesson_tree.pack(side='left', fill='both', expand=True)
        scroll = ttk.Scrollbar(container, orient='vertical', command=self.lesson_tree.yview)
        scroll.pack(side='right',fill='y')
        self.lesson_tree.configure(yscrollcommand=scroll.set)
        self.lesson_tree.bind('<Button-1>',self.toggle_lesson)
        self.lesson_tree.bind('<Double-1>',lambda e:self.add_selected())
        row = ttk.Frame(catalog, style='Card.TFrame')
        row.grid(row=4, column=0, sticky='ew', pady=(10, 0))
        ttk.Button(row,text='全选当前列表',command=self.select_all).pack(side='left')
        ttk.Button(row,text='加入队列',command=self.add_selected).pack(side='right')

        queue_card = ttk.Frame(frame, style='Panel.TFrame', padding=16)
        queue_card.grid(row=3,column=0,sticky='nsew')
        queue_card.columnconfigure(0,weight=1)
        queue_card.rowconfigure(1,weight=1)
        row = ttk.Frame(queue_card, style='Card.TFrame')
        row.grid(row=0,column=0,sticky='ew',pady=(0,10))
        ttk.Label(row,text='02  转录队列',style='Section.TLabel').pack(side='left')
        self.queue_count=ttk.Label(row,text='',style='CardMuted.TLabel')
        self.queue_count.pack(side='right')
        container=ttk.Frame(queue_card,style='Card.TFrame')
        container.grid(row=1,column=0,sticky='nsew')
        self.queue_tree=ttk.Treeview(container,columns=('title','status','stage'),show='headings',height=2)
        for col,text,width in [('title','课程与授课时间',350),('status','状态',72),('stage','当前阶段',200)]:
            self.queue_tree.heading(col,text=text)
            self.queue_tree.column(col,width=width,minwidth=72 if col=='status' else 120,stretch=col!='status')
        self.queue_tree.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(container,orient='vertical',command=self.queue_tree.yview)
        scroll.pack(side='right',fill='y')
        self.queue_tree.configure(yscrollcommand=scroll.set)
        for status,color in [('done','good'),('failed','urgent'),('paused','warn'),('running','accent')]:
            self.queue_tree.tag_configure(status,foreground=COLORS[color])
        row=ttk.Frame(queue_card,style='Card.TFrame')
        row.grid(row=2,column=0,sticky='ew',pady=(10,0))
        self.start_button=ttk.Button(row,text='开始 / 继续',command=self.start,style='Accent.TButton')
        self.start_button.pack(side='left')
        self.pause_button=ttk.Button(row,text='暂停队列',command=self.pause)
        self.pause_button.pack(side='left',padx=6)
        ttk.Button(row,text='重试选中',command=self.retry).pack(side='left')
        ttk.Button(row,text='移除选中',command=self.remove).pack(side='left',padx=6)
        ttk.Button(row,text='打开成果',command=self.open_output).pack(side='right')

        footer=ttk.Frame(frame)
        footer.grid(row=4,column=0,sticky='ew',pady=(14,0))
        self.status_var=tk.StringVar(value='就绪。选择回放后即可开始，无需寻找媒体地址。')
        self.status_label=ttk.Label(footer,textvariable=self.status_var,wraplength=830)
        self.status_label.pack(anchor='w',pady=(0,7))
        footer.bind('<Configure>',lambda event:self.status_label.configure(wraplength=max(200,event.width)))
        self.bar=ttk.Progressbar(footer,maximum=100)
        self.bar.pack(fill='x')
        self.time_var=tk.StringVar(value='本轮已用 --    当前阶段预计剩余 --')
        ttk.Label(footer,textvariable=self.time_var,style='Muted.TLabel').pack(anchor='w',pady=(7,0))
        ttk.Label(footer,text='自动识别稿需人工校对 · 仅保存音轨与文字',style='Muted.TLabel').pack(anchor='w',pady=(5,0))

    def save(self):
        atomic_json(DATA/'queue.json',self.tasks)

    def background(self, operation, callback):
        if self.busy or self.running:
            return
        self.busy=True;self.set_controls();self.bar.configure(mode='indeterminate');self.bar.start(12)
        def work():
            try:self.events.put(('callback',callback,operation()))
            except LoginRequired as error:self.events.put(('notice',str(error)))
            except Exception as error:self.events.put(('failure',redact(error)))
            finally:self.events.put(('idle',))
        threading.Thread(target=work,daemon=True).start()

    def load_courses(self):
        name = 'Chrome' if self.config.get('browser','chrome')=='chrome' else 'Ego'
        self.status_var.set(f'正在连接 {name}；如需登录，请在学校页面完成。')
        def done(result):
            self.courses=result['courses'];self.course_box['values']=[x['title'] for x in self.courses]
            atomic_json(DATA/'courses.json',self.courses)
            if self.courses:self.course_box.current(next((i for i,c in enumerate(self.courses) if c['id']==self.config.get('last_course')),0))
            self.status_var.set(f'已读取 {len(self.courses)} 门课程。请选择课程并点击“读取回放”。')
        self.background(lambda:self.browser.call('courses'),done)

    def load_recordings(self):
        index=self.course_box.current()
        if index<0:return messagebox.showinfo('选择课程','请先登录并选择课程。')
        course=self.courses[index];self.status_var.set('正在读取课程回放列表…')
        self.config['last_course']=course['id'];atomic_json(DATA/'config.json',self.config)
        def done(result):
            self.lessons=result['lessons'];self.checked.clear();self.refresh_lessons()
            self.status_var.set(f'已读取 {len(self.lessons)} 节回放。勾选需要的课程后加入队列。')
        self.background(lambda:self.browser.call('recordings',course_id=course['id'],course_title=course['title']),done)

    def paste_source(self):
        if self.busy or self.running:return
        source=simpledialog.askstring('粘贴回放链接','粘贴思源学堂的课堂回放入口链接：',parent=self.root)
        if not source:return
        try:source_ids(source)
        except ValueError as error:return messagebox.showerror('链接无法识别',str(error))
        self.status_var.set('正在读取回放名称和授课时间…')
        def done(result):
            lesson=result['lesson'];self.lessons=[lesson];self.checked={lesson['id']};self.refresh_lessons();self.add_selected()
        self.background(lambda:self.browser.call('inspect',source=source.strip()),done)

    def refresh_lessons(self):
        self.lesson_tree.delete(*self.lesson_tree.get_children())
        query=self.filter_var.get().strip().lower()
        for lesson in self.lessons:
            if query and query not in (lesson['title']+' '+lesson['date']).lower():continue
            self.lesson_tree.insert('', 'end', iid=lesson['id'],values=('☑' if lesson['id'] in self.checked else '☐',lesson['date'],lesson['time'],lesson['title']))
        self.catalog_label.configure(text=f'{len(self.lesson_tree.get_children())} 节回放 · 已勾选 {len(self.checked)} 节')

    def toggle_lesson(self,event):
        item=self.lesson_tree.identify_row(event.y)
        if item and self.lesson_tree.identify_column(event.x)=='#1':
            if item in self.checked:self.checked.remove(item)
            else:self.checked.add(item)
            self.refresh_lessons()
            return 'break'

    def select_all(self):
        visible=set(self.lesson_tree.get_children())
        if visible and visible<=self.checked:self.checked-=visible
        else:self.checked|=visible
        self.refresh_lessons()

    def add_selected(self):
        selected=self.checked or set(self.lesson_tree.selection())
        known={x['source'] for x in self.tasks};added=0
        for lesson in self.lessons:
            if lesson['id'] in selected and lesson['source'] not in known:
                self.tasks.append({**lesson,'status':'pending','stage':'等待开始','outputs':[]});known.add(lesson['source']);added+=1
        self.save();self.refresh_queue();self.status_var.set(f'已加入 {added} 节。点击“开始 / 继续”即可。')
        if not added and selected:
            existing=next((t for t in self.tasks if t['id'] in selected),None)
            if existing:
                self.queue_tree.selection_set(existing['id']);self.queue_tree.see(existing['id'])
                self.status_var.set('该回放已在队列中；已完成的可直接打开成果，或选中后重试导出。')

    def refresh_queue(self):
        selected=self.queue_tree.selection()
        self.queue_tree.delete(*self.queue_tree.get_children())
        for task in self.tasks:
            self.queue_tree.insert('', 'end',iid=task['id'],values=(task['course']+'  '+task['date']+' '+task['time'],STATUS[task['status']],task.get('stage','')),tags=(task['status'],))
        for item in selected:
            if self.queue_tree.exists(item):self.queue_tree.selection_add(item)
        self.queue_count.configure(text=f'{sum(t["status"]=="done" for t in self.tasks)} / {len(self.tasks)} 已完成')

    def start(self):
        if self.running or self.busy:return
        if self.checked:self.add_selected()
        if not any(t['status'] in ('pending','paused','failed') for t in self.tasks):
            return self.status_var.set('没有待处理任务，请先加入课程回放。')
        self.stop.clear();self.running=True;self.work_started=time.monotonic();self.set_controls()
        threading.Thread(target=self.run_queue,daemon=True).start()

    def run_queue(self):
        try:
            for task in self.tasks:
                if self.stop.is_set():break
                if task['status']=='done':continue
                self.active_id=task['id'];task['status']='running';task['stage']='定位回放';self.save();self.events.put(('queue',))
                directory=DATA/'cache'/(task['course_id']+'_'+task['id']);directory.mkdir(parents=True,exist_ok=True)
                marker=directory/'cancel.request'
                if marker.exists():marker.unlink()  # Only an explicit Start/Continue clears this task's pause.
                for attempt in range(2):
                    if self.stop.is_set():break
                    try:
                        media=[]
                        audio_cache=read_json(directory/'audio-parts.json',{})
                        route=self.config.get('route','auto')
                        cache_matches=route=='auto' or audio_cache.get('route')==int(route)
                        if not audio_cache.get('complete') or not cache_matches:
                            self.events.put(('progress',{'stage':'定位回放','done':0,'total':0}))
                            media=self.browser.call('resolve',source=task['source'])['media']
                        if self.stop.is_set():break
                        self.job=Job()
                        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('CODEX','OPENAI','ANTHROPIC'))}
                        env.update(PYTHONIOENCODING='utf-8',PYTHONUTF8='1')
                        executable=str(Path(sys.executable).with_name('python.exe'))
                        self.worker=popen([executable,str(ROOT/'worker.py'),'--job',self.job.name,'--cache',str(directory)],
                                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
                        self.worker.stdin.write((json.dumps({'config':self.config,'lesson':{k:task[k] for k in ('id','course_id','course','title','date','time','source')},'media':media},ensure_ascii=False)+'\n').encode('utf8'))
                        self.worker.stdin.close()
                        outcome=None
                        for raw in iter(self.worker.stdout.readline,b''):
                            if self.stop.is_set():break
                            try:event=json.loads(raw.decode('utf8'))
                            except (ValueError,UnicodeError):continue
                            if event['type']=='progress':self.events.put(('progress',event))
                            elif event['type']=='notice':self.events.put(('notice',event['message']))
                            elif event['type'] in ('done','error','cancelled'):outcome=event
                        code=self.worker.wait()
                        errors=self.worker.stderr.read().decode('utf8',errors='replace')
                        if self.stop.is_set():break
                        if outcome and outcome['type']=='done':
                            task.update(status='done',stage='四种格式已导出',outputs=outcome['outputs']);break
                        message=(outcome or {}).get('message') or ('后台识别未完成：'+redact(errors[-600:]))
                        if attempt==0 and not read_json(directory/'audio-parts.json',{}).get('complete'):
                            self.events.put(('notice','正在重新获取学校音轨并从断点继续…'));continue
                        raise RuntimeError(message)
                    except Exception as error:
                        if not self.stop.is_set():task.update(status='failed',stage=redact(error))
                        break
                    finally:
                        if self.job:self.job.close();self.job=None
                        if self.worker:
                            for pipe in (self.worker.stdout,self.worker.stderr):
                                if pipe:pipe.close()
                            self.worker=None
                if self.stop.is_set():task.update(status='paused',stage='已保留断点')
                self.save();self.events.put(('queue',))
            self.events.put(('finished',))
        except Exception as error:
            self.events.put(('failure',redact(error)));self.events.put(('finished',))
        finally:
            if self.job:self.job.close();self.job=None
            self.active_id=None

    def pause(self):
        if not self.running:return
        self.stop.set();self.browser.cancel()
        if self.active_id:
            task=next((t for t in self.tasks if t['id']==self.active_id),None)
            if task:
                folder=DATA/'cache'/(task['course_id']+'_'+task['id']);folder.mkdir(parents=True,exist_ok=True)
                (folder/'cancel.request').write_text('Paused by user',encoding='utf8')
        if self.job:self.job.close()
        self.status_var.set('正在暂停，音轨和转写断点会保留…')

    def retry(self):
        if self.running:return
        selection=set(self.queue_tree.selection())
        for task in self.tasks:
            if task['id'] in selection:task.update(status='pending',stage='等待从断点继续')
        self.save();self.refresh_queue();self.start()

    def remove(self):
        if self.running:return
        selected=set(self.queue_tree.selection())
        self.tasks=[t for t in self.tasks if t['id'] not in selected]
        self.save();self.refresh_queue()
        self.status_var.set('已从队列移除；已有音轨、断点和导出文件未删除。')

    def open_output(self):
        selected=self.queue_tree.selection()
        task=next((t for t in self.tasks if t['id'] in selected),None)
        path=output_folder(self.config,task) if task else Path(self.config['output'])
        if not path.exists():path=Path(self.config['output']);path.mkdir(parents=True,exist_ok=True)
        os.startfile(str(path))

    def settings(self):
        if self.running or self.busy:return
        dialog=tk.Toplevel(self.root);dialog.title('设置');dialog.geometry('800x560');dialog.transient(self.root)
        frame=ttk.Frame(dialog,padding=18);frame.pack(fill='both',expand=True)
        values={key:tk.StringVar(value=self.config.get(key,'')) for key in ('output','sense_model','whisper_model','chrome','ego')}
        labels={'output':'成果保存目录','sense_model':'已有中文模型目录','whisper_model':'已有 Whisper 模型目录','chrome':'Chrome 程序','ego':'Ego 工具（可选）'}
        for key in values:
            row=ttk.Frame(frame);row.pack(fill='x',pady=5)
            ttk.Label(row,text=labels[key],width=19).pack(side='left');ttk.Entry(row,textvariable=values[key]).pack(side='left',fill='x',expand=True)
            def browse(k=key):
                value=filedialog.askopenfilename(parent=dialog) if k in ('ego','chrome') else filedialog.askdirectory(parent=dialog)
                if value:values[k].set(value)
            ttk.Button(row,text='选择',command=browse).pack(side='left',padx=(6,0))
        browsers=['Chrome（默认）','Ego（兼容选项）'];browser=tk.StringVar(value=browsers[0 if self.config.get('browser','chrome')=='chrome' else 1])
        row=ttk.Frame(frame);row.pack(fill='x',pady=5);ttk.Label(row,text='浏览器',width=19).pack(side='left');ttk.Combobox(row,textvariable=browser,values=browsers,state='readonly',width=30).pack(side='left')
        engines=['自动选择（推荐）','中文识别（CPU）','Whisper（GPU 优先）'];engine=tk.StringVar(value=engines[{'auto':0,'sense':1,'whisper':2}.get(self.config['engine'],0)])
        row=ttk.Frame(frame);row.pack(fill='x',pady=9);ttk.Label(row,text='识别方式',width=19).pack(side='left');ttk.Combobox(row,textvariable=engine,values=engines,state='readonly',width=30).pack(side='left')
        routes=['自动选择','第一音轨','第二音轨'];route=tk.StringVar(value=routes[{'auto':0,'0':1,'1':2}.get(self.config['route'],0)])
        row=ttk.Frame(frame);row.pack(fill='x',pady=4);ttk.Label(row,text='音轨',width=19).pack(side='left');ttk.Combobox(row,textvariable=route,values=routes,state='readonly',width=30).pack(side='left')
        ttk.Label(frame,text='默认使用已安装的 Chrome，首次需在专属窗口登录学校。\n会话保存在助手专属目录，不读取日常 Chrome 配置；不自动下载模型。',style='Muted.TLabel').pack(anchor='w',pady=12)
        def apply():
            backend=['chrome','ego'][browsers.index(browser.get())]
            if backend!=self.config.get('browser','chrome'):self.browser.cancel()
            self.config.update({k:v.get() for k,v in values.items()});self.config['engine']=['auto','sense','whisper'][engines.index(engine.get())];self.config['route']=['auto','0','1'][routes.index(route.get())]
            self.config['browser']=backend
            atomic_json(DATA/'config.json',self.config);self.browser.config=self.config;dialog.destroy()
        ttk.Button(frame,text='保存设置',command=apply,style='Accent.TButton').pack(anchor='e')

    def set_controls(self):
        state='disabled' if self.running or self.busy else 'normal'
        for button in (self.login_button,self.read_button,self.paste_button,self.start_button):button.configure(state=state)
        self.course_box.configure(state='disabled' if self.running or self.busy else 'readonly')

    def poll(self):
        if self.closing:return
        try:
            while True:
                event=self.events.get_nowait();kind=event[0]
                if kind=='callback':event[1](event[2])
                elif kind=='idle':self.busy=False;self.bar.stop();self.bar.configure(mode='determinate');self.set_controls()
                elif kind=='queue':self.refresh_queue()
                elif kind=='failure':self.status_var.set(event[1]);messagebox.showerror('未完成',event[1],parent=self.root)
                elif kind=='notice':self.status_var.set(event[1])
                elif kind=='progress':
                    p=event[1];phase=p['stage'];now=time.monotonic()
                    if phase!=self.last_phase:self.last_phase=phase;self.phase_start=now;self.phase_base=p['done']
                    self.current_progress=p
                    if p['total']>0:
                        self.bar.stop();self.bar.configure(mode='determinate');self.bar['value']=min(100,100*p['done']/p['total'])
                        detail=f'{p["done"]:.0f} / {p["total"]:.0f}' + (' 秒' if phase not in ('导出文件','已完成') else '')
                    else:self.bar.configure(mode='indeterminate');self.bar.start(12);detail=''
                    self.status_var.set(phase+'  '+detail+'  '+p.get('detail',''))
                    task=next((t for t in self.tasks if t['id']==self.active_id),None)
                    if task:task['stage']=phase;self.refresh_queue()
                elif kind=='finished':
                    self.running=False;self.busy=False;self.bar.stop();self.set_controls();self.save();self.refresh_queue()
                    failed=sum(t['status']=='failed' for t in self.tasks)
                    self.status_var.set('已暂停，点击“开始 / 继续”可从断点续跑。' if self.stop.is_set() else (f'队列处理结束，{failed} 节失败，可选中后重试。' if failed else '全部完成。点击“打开成果目录”查看文字稿与字幕。'))
                    threading.Thread(target=self.browser.close,daemon=True).start()
        except queue.Empty:pass
        if self.running and self.work_started:
            elapsed=time.monotonic()-self.work_started;remaining='--'
            p=self.current_progress
            if p and p['total']>0 and self.phase_start:
                delta=p['done']-self.phase_base;duration=time.monotonic()-self.phase_start
                if delta>0 and duration>2:remaining=self.clock((p['total']-p['done'])/delta*duration)
            self.time_var.set('本轮已用 '+self.clock(elapsed)+'    当前阶段预计剩余 '+remaining)
        self.poll_timer = self.root.after(150,self.poll)

    @staticmethod
    def clock(seconds):
        s=max(0,int(seconds));return f'{s//3600:02d}:{s//60%60:02d}:{s%60:02d}'

    def close(self):
        if self.closing:return
        self.pause();self.closing=True
        if self.job:self.job.close()
        self.browser.cancel()
        self.save()
        for timer in (self.poll_timer, self.startup_timer):
            if timer:self.root.after_cancel(timer)
        self.root.destroy()


def main():
    DATA.mkdir(exist_ok=True)
    mutex=None
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR];k.CreateMutexW.restype=wintypes.HANDLE
        import hashlib
        mutex=k.CreateMutexW(None,False,'Local\\SiyuanTranscriberGUI-'+hashlib.sha256(str(ROOT).encode()).hexdigest()[:16])
        if ctypes.get_last_error()==183:
            tk.Tk().withdraw();messagebox.showinfo('已经打开','课堂转录助手已经在运行，请使用现有窗口。');return
    root=tk.Tk()
    try:Application(root);root.mainloop()
    except Exception as error:messagebox.showerror('无法启动',redact(error));root.destroy()
    finally:
        if mutex:
            k.CloseHandle.argtypes=[wintypes.HANDLE];k.CloseHandle(mutex)


if __name__=='__main__':main()
