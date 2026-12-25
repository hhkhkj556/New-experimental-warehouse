"""RuozhiMark desktop benchmark interface."""
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from benchmark import load_bank, prepare, evaluate, export, CATEGORIES
from scout_core import Client

class App:
    def __init__(self,root):
        self.root=root;self.events=queue.Queue();self.stop=threading.Event();self.runs=[];self.cohort=None;self.busy=False
        self.bank,self.sha=load_bank()
        root.title('RuozhiMark · AI 智商质检中心');root.geometry('1000x730');root.minsize(780,600)
        root.configure(bg='#edf1f5')
        s=ttk.Style(root);s.theme_use('clam')
        s.configure('TFrame',background='#edf1f5');s.configure('TLabel',background='#edf1f5',foreground='#16283b',font=('Microsoft YaHei UI',10))
        s.configure('Title.TLabel',font=('Microsoft YaHei UI',23,'bold'))
        s.configure('TButton',padding=(10,7));s.configure('TCheckbutton',background='#edf1f5')
        s.configure('Treeview',rowheight=28,font=('Microsoft YaHei UI',10));s.configure('Treeview.Heading',font=('Microsoft YaHei UI',10,'bold'))
        p=ttk.Frame(root,padding=20);p.pack(fill='both',expand=True);p.columnconfigure(1,weight=1);p.rowconfigure(9,weight=1)
        self.url=tk.StringVar(value='http://127.0.0.1:11434/v1');self.key=tk.StringVar();self.models=tk.StringVar()
        self.label=tk.StringVar();self.seed=tk.StringVar(value='2026');self.mode=tk.StringVar(value='快速 · 6 题');self.proxy=tk.BooleanVar(value=True)
        ttk.Label(p,text='RuozhiMark',style='Title.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Label(p,text='36 道原创题 · 18 对陷阱与对照 · v0.1.0').grid(row=0,column=2,sticky='e')
        ttk.Label(p,text='接口基础地址').grid(row=1,column=0,sticky='w',pady=5)
        ttk.Entry(p,textvariable=self.url).grid(row=1,column=1,columnspan=2,sticky='ew')
        ttk.Label(p,text='API Key（不保存）').grid(row=2,column=0,sticky='w',pady=5)
        ttk.Entry(p,textvariable=self.key,show='•').grid(row=2,column=1,sticky='ew')
        ttk.Checkbutton(p,text='使用系统代理',variable=self.proxy).grid(row=2,column=2,sticky='w')
        ttk.Label(p,text='模型 ID（逗号分隔）').grid(row=3,column=0,sticky='w',pady=5)
        ttk.Entry(p,textvariable=self.models).grid(row=3,column=1,columnspan=2,sticky='ew')
        ttk.Label(p,text='运行标签（可选，例如本地）').grid(row=4,column=0,sticky='w',pady=5)
        ttk.Entry(p,textvariable=self.label).grid(row=4,column=1,columnspan=2,sticky='ew')
        opt=ttk.Frame(p);opt.grid(row=5,column=0,columnspan=3,sticky='ew',pady=5)
        ttk.Label(opt,text='题量').pack(side='left')
        ttk.Combobox(opt,textvariable=self.mode,values=['快速 · 6 题','标准 · 18 题','完整 · 36 题'],state='readonly',width=17).pack(side='left',padx=7)
        ttk.Label(opt,text='随机种子').pack(side='left')
        ttk.Entry(opt,textvariable=self.seed,width=10).pack(side='left',padx=7)
        ttk.Label(opt,text='相同题库、题量和种子才进入同一排行榜。').pack(side='left',padx=4)
        actions=ttk.Frame(p);actions.grid(row=6,column=0,columnspan=3,sticky='ew',pady=8)
        self.start_btn=ttk.Button(actions,text='开始跑分',command=self.start);self.start_btn.pack(side='left',padx=(0,7))
        self.list_btn=ttk.Button(actions,text='查询可用模型',command=self.list_models);self.list_btn.pack(side='left',padx=7)
        self.stop_btn=ttk.Button(actions,text='停止',command=self.stop.set,state='disabled');self.stop_btn.pack(side='left',padx=7)
        ttk.Button(actions,text='导出完整 JSON',command=self.save).pack(side='left',padx=7)
        self.clear_btn=ttk.Button(actions,text='清空排行榜',command=self.clear);self.clear_btn.pack(side='left',padx=7)
        self.progress=ttk.Progressbar(p,mode='determinate');self.progress.grid(row=7,column=0,columnspan=3,sticky='ew')
        self.status=ttk.Label(p,text='就绪：模型调用可能产生 API 费用。');self.status.grid(row=8,column=0,columnspan=3,sticky='w',pady=8)
        panes=ttk.Panedwindow(p,orient='vertical');panes.grid(row=9,column=0,columnspan=3,sticky='nsew')
        top=ttk.Frame(panes);bottom=ttk.Frame(panes);panes.add(top,weight=1);panes.add(bottom,weight=1)
        ttk.Label(top,text='排行榜 · 仅无接口错误的完整运行参与排名').pack(anchor='w')
        cols=('name','score','trap','control','pair','coverage','state')
        self.tree=ttk.Treeview(top,columns=cols,show='headings',height=6)
        for col,title,width in zip(cols,['模型','总分','陷阱','对照','成对','覆盖','状态'],[250,75,75,75,75,90,100]):
            self.tree.heading(col,text=title);self.tree.column(col,width=width,anchor='w' if col=='name' else 'center')
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.details)
        ttk.Label(bottom,text='运行日志 / 错题复盘（点击排行榜查看）').pack(anchor='w',pady=(5,0))
        self.log=tk.Text(bottom,wrap='word',height=9,bg='#ffffff',fg='#20384d',font=('Consolas',10),relief='flat',padx=10,pady=8,state='disabled')
        self.log.pack(fill='both',expand=True)
        root.after(70,self.poll)

    def write(self,txt,clear=False):
        self.log.configure(state='normal')
        if clear:self.log.delete('1.0','end')
        self.log.insert('end',txt+'\n');self.log.see('end');self.log.configure(state='disabled')
    def client(self):return Client(self.url.get(),self.key.get(),self.proxy.get())
    def lock(self,value):
        self.busy=value
        for b in (self.start_btn,self.list_btn,self.clear_btn):b.configure(state='disabled' if value else 'normal')
        self.stop_btn.configure(state='normal' if value else 'disabled')
    def list_models(self):
        try:client=self.client()
        except Exception as e:messagebox.showerror('API',str(e));return
        self.lock(True)
        def worker():
            try:self.events.put(('models',client.models()))
            except Exception as e:self.events.put(('error',client.redact(e)))
            finally:self.events.put(('done',None))
        threading.Thread(target=worker,daemon=True).start()
    def start(self):
        try:
            client=self.client()
            models=list(dict.fromkeys(x.strip() for x in self.models.get().split(',') if x.strip()))
            if not models:raise ValueError('请输入至少一个模型 ID。')
            seed=int(self.seed.get())
            count={'快速 · 6 题':3,'标准 · 18 题':9,'完整 · 36 题':0}[self.mode.get()]
            qs=prepare(self.bank,seed,count)
            cohort=(self.sha,seed,tuple(q['id'] for q in qs))
            if self.cohort and self.cohort!=cohort:
                raise ValueError('已有不同配置的测试结果。请先导出并清空排行榜。')
            label=self.label.get()
        except Exception as e:messagebox.showerror('无法启动',str(e));return
        total=len(models)*len(qs)
        if not messagebox.askyesno('开始测试',f'将发送最多 {total} 次 API 请求。云端接口可能收费。继续？'):return
        self.cohort=cohort;self.stop.clear();self.lock(True);self.progress.configure(maximum=total,value=0)
        self.status.configure(text=f'运行中 · 0/{total}');self.write(f'开始测试：{len(models)} 个模型 / {len(qs)} 道题。')
        def worker():
            try:
                for model in models:
                    if self.stop.is_set():break
                    self.events.put(('log','▶ '+client.redact(model)))
                    run=evaluate(client,model,qs,self.sha,seed,lambda r:self.events.put(('row',r)),self.stop.is_set,label)
                    self.events.put(('run',run))
            except Exception as e:self.events.put(('error',client.redact(e)))
            finally:self.events.put(('done',None))
        threading.Thread(target=worker,daemon=True).start()
    def rank(self):
        self.tree.delete(*self.tree.get_children())
        order=sorted(enumerate(self.runs),key=lambda kv:(not kv[1]['complete'],-(kv[1]['summary']['overall']['percent'] or 0),-(kv[1]['summary']['pair_percent'] or 0)))
        for i,r in order:
            s=r['summary'];n=s['overall']['total']-s['overall']['errors']
            name=(r['label']+' / ' if r['label'] else '')+r['model']
            fmt=lambda x:'—' if x is None else f'{x:g}%'
            values=(name,fmt(s['overall']['percent']) if r['complete'] else '—',fmt(s['trap']['percent']),fmt(s['control']['percent']),fmt(s['pair_percent']),f"{n}/{r['planned']}",'已完成' if r['complete'] else '未排名')
            self.tree.insert('','end',iid=str(i),values=values)
    def details(self,_evt=None):
        sel=self.tree.selection()
        if not sel:return
        r=self.runs[int(sel[0])];s=r['summary']
        self.write(f"模型：{r['model']} | 格式不合规 {s['overall']['invalid']} | API 错误 {s['overall']['errors']} | 平均耗时 {s['mean_seconds']} 秒",True)
        for cat,results in s['categories'].items():
            if results['total']:self.write(f"{CATEGORIES[cat]}：{results['correct']}/{results['total']}")
        for row in r['rows']:
            if row['status']!='correct':
                self.write(f"\n{row['id']} [{row['status']}] {row['question']}\n正确答案：{row['correct']} · {row['explanation']}\n模型回答：{row['raw']}")
    def save(self):
        if not self.runs:messagebox.showinfo('导出','暂无已结束的运行。');return
        path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='ruozhimark-results.json',filetypes=[('JSON','*.json')])
        if path:
            try:export(path,self.runs)
            except OSError as e:messagebox.showerror('导出失败',str(e))
    def clear(self):
        self.runs.clear();self.cohort=None;self.rank();self.write('排行榜已清空。',True);self.status.configure(text='就绪')
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='models':
                    self.write('可用模型：\n'+'\n'.join(data))
                    if len(data)==1:self.models.set(data[0])
                elif kind=='log':self.write(data)
                elif kind=='error':self.write('ERROR: '+data)
                elif kind=='row':
                    self.progress['value']+=1
                    self.status.configure(text=f"运行中 · {int(self.progress['value'])}/{int(self.progress['maximum'])}")
                    self.write(f"{data['id']} {data['status']} ({data['seconds']:.2f}s)")
                elif kind=='run':self.runs.append(data);self.rank()
                elif kind=='done':
                    self.lock(False);self.status.configure(text='已停止（保留结果）' if self.stop.is_set() else '任务结束')
        except queue.Empty:pass
        self.root.after(70,self.poll)

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
