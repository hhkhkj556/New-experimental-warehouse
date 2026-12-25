"""Desktop control panel and RuozhiMark comparison runner."""
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from proxy import Proxy, PROFILES
from compare import compare, benchmark_module
from scout_core import Client

class App:
    def __init__(self,root):
        self.root=root;self.proxy=None;self.events=queue.Queue();self.busy=False;self.stop_event=threading.Event();self.runs=[]
        self.chats={p:[] for p in PROFILES}
        root.title('DegradeAI · 模型能力限制实验室');root.geometry('950x730');root.minsize(760,590)
        root.configure(bg='#eef1f5');style=ttk.Style(root);style.theme_use('clam')
        style.configure('TFrame',background='#eef1f5');style.configure('TLabel',background='#eef1f5',foreground='#142b43',font=('Microsoft YaHei UI',10))
        style.configure('Title.TLabel',font=('Microsoft YaHei UI',23,'bold'));style.configure('TButton',padding=(10,7));style.configure('TCheckbutton',background='#eef1f5')
        self.url=tk.StringVar(value='http://127.0.0.1:11434/v1');self.key=tk.StringVar();self.model=tk.StringVar()
        self.port=tk.StringVar(value='8765');self.sysproxy=tk.BooleanVar(value=True);self.limit=tk.StringVar(value='none')
        self.profile=tk.StringVar(value='degrade-75');self.pairs=tk.StringVar(value='3');self.seed=tk.StringVar(value='2026');self.prompt=tk.StringVar()
        self.addr=tk.StringVar(value='尚未启动');self.localtoken=tk.StringVar();self.show=tk.BooleanVar(value=False)
        main=ttk.Frame(root,padding=18);main.pack(fill='both',expand=True);main.columnconfigure(1,weight=1);main.rowconfigure(10,weight=1)
        ttk.Label(main,text='DegradeAI',style='Title.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Label(main,text='v0.2.0 · 正常作答模式').grid(row=0,column=2,sticky='e')
        self.config=[]
        for row,label,var in [(1,'上游 API 基础地址',self.url),(2,'上游 API Key（仅会话）',self.key),(3,'真实模型 ID',self.model)]:
            ttk.Label(main,text=label).grid(row=row,column=0,sticky='w',pady=4)
            w=ttk.Entry(main,textvariable=var,show='•' if row==2 else '');w.grid(row=row,column=1,columnspan=2,sticky='ew');self.config.append(w)
        opts=ttk.Frame(main);opts.grid(row=4,column=0,columnspan=3,sticky='ew',pady=5)
        ttk.Label(opts,text='本地端口').pack(side='left')
        port=ttk.Entry(opts,textvariable=self.port,width=7);port.pack(side='left',padx=6);self.config.append(port)
        proxy=ttk.Checkbutton(opts,text='上游使用系统代理',variable=self.sysproxy);proxy.pack(side='left',padx=6);self.config.append(proxy)
        ttk.Label(opts,text='可选上游 token 参数').pack(side='left',padx=(12,4))
        limits=ttk.Combobox(opts,textvariable=self.limit,values=['none','max_tokens','max_completion_tokens'],state='readonly',width=24);limits.pack(side='left');self.config.append(limits)
        buttons=ttk.Frame(main);buttons.grid(row=5,column=0,columnspan=3,sticky='ew',pady=6)
        self.start_button=ttk.Button(buttons,text='启动本地代理',command=self.start);self.start_button.pack(side='left')
        self.shutdown_button=ttk.Button(buttons,text='停止代理',command=self.shutdown,state='disabled');self.shutdown_button.pack(side='left',padx=6)
        ttk.Label(main,text='RuozhiMark API 地址').grid(row=6,column=0,sticky='w')
        ttk.Entry(main,textvariable=self.addr,state='readonly').grid(row=6,column=1,sticky='ew',pady=4)
        ttk.Button(main,text='复制地址',command=lambda:self.copy(self.addr.get())).grid(row=6,column=2)
        ttk.Label(main,text='本地临时 API Key').grid(row=7,column=0,sticky='w')
        token=ttk.Entry(main,textvariable=self.localtoken,state='readonly',show='•');token.grid(row=7,column=1,sticky='ew')
        ttk.Button(main,text='复制本地 Key',command=lambda:self.copy(self.localtoken.get())).grid(row=7,column=2)
        controls=ttk.Frame(main);controls.grid(row=8,column=0,columnspan=3,sticky='ew',pady=(10,4))
        ttk.Label(controls,text='测试配置').pack(side='left')
        ttk.Combobox(controls,textvariable=self.profile,values=list(PROFILES),state='readonly',width=17).pack(side='left',padx=6)
        ttk.Label(controls,text='题对数 (0=全部)').pack(side='left',padx=(8,3))
        ttk.Entry(controls,textvariable=self.pairs,width=5).pack(side='left')
        ttk.Label(controls,text='种子').pack(side='left',padx=(8,3))
        ttk.Entry(controls,textvariable=self.seed,width=8).pack(side='left')
        self.compare_button=ttk.Button(controls,text='与原始模型跑分对比',command=self.run_compare,state='disabled');self.compare_button.pack(side='left',padx=8)
        self.cancel_button=ttk.Button(controls,text='停止测试',command=self.stop_event.set,state='disabled');self.cancel_button.pack(side='left')
        self.status=ttk.Label(main,text='就绪：本地代理仅监听 127.0.0.1；真实 API 调用可能收费。');self.status.grid(row=9,column=0,columnspan=3,sticky='w',pady=5)
        panes=ttk.Panedwindow(main,orient='vertical');panes.grid(row=10,column=0,columnspan=3,sticky='nsew')
        upper=ttk.Frame(panes);lower=ttk.Frame(panes);panes.add(upper,weight=1);panes.add(lower,weight=2)
        row=ttk.Frame(upper);row.pack(fill='x')
        ttk.Label(row,text='RuozhiMark 对照结果（真实运行后显示）').pack(side='left')
        ttk.Button(row,text='导出报告',command=self.save).pack(side='right')
        self.table=ttk.Treeview(upper,columns=('profile','score','trap','control','delta','coverage'),show='headings',height=3)
        for c,t,w in [('profile','配置',150),('score','总分',85),('trap','陷阱题',85),('control','对照题',85),('delta','变化百分点',110),('coverage','覆盖 / 状态',140)]:
            self.table.heading(c,text=t);self.table.column(c,width=w,anchor='center')
        self.table.pack(fill='both',expand=True)
        ttk.Label(lower,text='日常聊天与运行日志 · 不会自动上传').pack(anchor='w')
        self.log=tk.Text(lower,wrap='word',state='disabled',bg='white',fg='#1c3048',font=('Consolas',10),relief='flat',padx=10,pady=8)
        self.log.pack(fill='both',expand=True)
        chat=ttk.Frame(main);chat.grid(row=11,column=0,columnspan=3,sticky='ew',pady=(8,0));chat.columnconfigure(0,weight=1)
        ttk.Entry(chat,textvariable=self.prompt).grid(row=0,column=0,sticky='ew')
        self.send_button=ttk.Button(chat,text='发送聊天',command=self.chat,state='disabled');self.send_button.grid(row=0,column=1,padx=6)
        ttk.Button(chat,text='清空聊天记录',command=self.clear_chat).grid(row=0,column=2)
        root.protocol('WM_DELETE_WINDOW',self.quit);root.after(80,self.poll)
    def write(self,text):
        self.log.configure(state='normal');self.log.insert('end',text+'\n');self.log.see('end');self.log.configure(state='disabled')
    def copy(self,text):
        if text and self.proxy:self.root.clipboard_clear();self.root.clipboard_append(text);self.status.configure(text='已复制，请仅用于本地客户端。')
    def controls(self):
        ready=self.proxy is not None
        self.start_button.configure(state='disabled' if ready or self.busy else 'normal')
        self.shutdown_button.configure(state='normal' if ready and not self.busy else 'disabled')
        for b in (self.compare_button,self.send_button):b.configure(state='normal' if ready and not self.busy else 'disabled')
        self.cancel_button.configure(state='normal' if self.busy else 'disabled')
        for w in self.config:w.configure(state='disabled' if ready else ('readonly' if isinstance(w,ttk.Combobox) else 'normal'))
    def start(self):
        try:
            port=int(self.port.get())
            if not 0<=port<=65535:raise ValueError('端口号应在 0 到 65535 之间。')
            self.proxy=Proxy(self.url.get(),self.model.get(),self.key.get(),self.sysproxy.get(),port,None if self.limit.get()=='none' else self.limit.get())
            self.proxy.start()
        except Exception as exc:
            self.proxy=None;messagebox.showerror('启动失败',str(exc));return
        self.addr.set(self.proxy.url);self.localtoken.set(self.proxy.token);self.controls()
        self.status.configure(text='代理已启动 · 本地 Key 每次启动重新生成。')
        self.write('已启动。模型别名：'+', '.join(PROFILES)+'。可在 RuozhiMark 中直接调用。')
    def shutdown(self):
        if self.proxy:self.proxy.close();self.proxy=None
        self.localtoken.set('');self.addr.set('尚未启动');self.chats={p:[] for p in PROFILES};self.controls();self.status.configure(text='代理已停止')
    def clear_chat(self):
        if not self.busy:self.chats={p:[] for p in PROFILES};self.write('聊天上下文已清空。')
    def chat(self):
        if not self.proxy or self.busy:return
        t=self.prompt.get().strip()
        if not t:return
        profile=self.profile.get();client=Client(self.proxy.url,self.proxy.token,False,timeout=65)
        self.prompt.set('');self.write(f'[{profile}] 你：{t}');history=self.chats[profile]+[{'role':'user','content':t}]
        self.busy=True;self.controls()
        def work():
            try:
                with client.open('/chat/completions',{'model':profile,'messages':history,'stream':False}) as response:data=json.loads(response.read())
                answer=data['choices'][0]['message'].get('content') or ''
                self.events.put(('chat',(profile,history,answer)))
            except Exception as exc:self.events.put(('error',client.redact(exc)))
            finally:self.events.put(('done',None))
        threading.Thread(target=work,daemon=True).start()
    def run_compare(self):
        if not self.proxy or self.busy:return
        try:
            if self.profile.get()=='baseline':raise ValueError('请选择一个降智配置。')
            bench=benchmark_module();bank,_=bench.load_bank()
            n=int(self.pairs.get());seed=int(self.seed.get());qs=bench.prepare(bank,seed,n)
        except Exception as e:messagebox.showerror('无法开始',str(e));return
        if not messagebox.askyesno('开始对照实验',f'将调用同一个上游模型最多 {len(qs)*2} 次，可能产生费用。继续？'):return
        self.busy=True;self.stop_event.clear();self.controls()
        proxy=self.proxy;profile=self.profile.get()
        self.status.configure(text='RuozhiMark 对照测试运行中…')
        def work():
            try:
                runs=compare(proxy.url,proxy.token,['baseline',profile],seed,n,lambda p,row:self.events.put(('log',f"{p}: {row['id']} {row['status']}")),self.stop_event.is_set)
                self.events.put(('results',runs))
            except Exception as exc:self.events.put(('error',proxy.client.redact(exc)))
            finally:self.events.put(('done',None))
        threading.Thread(target=work,daemon=True).start()
    def save(self):
        if not self.runs:messagebox.showinfo('导出','尚无测试结果。');return
        path=filedialog.asksaveasfilename(initialfile='degradeai-results.json',defaultextension='.json',filetypes=[('JSON','*.json')])
        if path:
            try:benchmark_module().export(path,self.runs)
            except Exception as exc:messagebox.showerror('导出失败',str(exc))
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='chat':
                    p,h,a=data;self.chats[p]=h+[{'role':'assistant','content':a}];self.write(f'[{p}] AI：{a}')
                elif kind=='results':
                    self.runs=data;self.table.delete(*self.table.get_children())
                    for r in data:
                        s=r['summary'];fmt=lambda n:'—' if n is None else f'{n:g}%'
                        d=r['delta_points']
                        self.table.insert('','end',values=(r['model'],fmt(s['overall']['percent']) if r['complete'] else '—',fmt(s['trap']['percent']),fmt(s['control']['percent']),'—' if d is None else f'{d:+g}',f"{s['overall']['total']-s['overall']['errors']}/{r['planned']}"+(' 完成' if r['complete'] else ' 未完成')))
                elif kind=='log':self.write(data)
                elif kind=='error':self.write('ERROR: '+data)
                elif kind=='done':self.busy=False;self.controls();self.status.configure(text='任务结束')
        except queue.Empty:pass
        self.root.after(80,self.poll)
    def quit(self):
        if self.busy and not messagebox.askyesno('退出','运行中的请求无法立即取消，仍可能产生费用。退出？'):return
        self.stop_event.set();self.shutdown();self.root.destroy()

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
