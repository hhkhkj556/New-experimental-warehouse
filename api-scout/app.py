"""API Scout desktop GUI. Python 3.10+ with Tkinter."""
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from scout_core import Client, diagnose

WORDS = {
    'title':('API Scout · API 侦察器', 'API Scout'),
    'endpoint':('API 基础地址', 'API base URL'), 'key':('API 密钥（仅本次会话）','API key (session only)'),
    'proxy':('使用系统代理','Use system proxy'), 'stream':('流式测试','Streaming test'),
    'models':('获取模型','List models'), 'test':('测试选中模型','Test selected models'),
    'diag':('网络诊断','Network diagnostics'), 'export':('导出结果','Export results'),
    'manual':('或手动输入模型 ID（逗号分隔）','Or enter model IDs (comma-separated)'),
    'prompt':('测试提示词','Test prompt'), 'results':('测试结果','Results'),
    'ready':('就绪','Ready'), 'working':('正在执行…','Working…'),
    'select':('请选择模型，或手动输入模型 ID。','Select models or enter model IDs.'),
    'done':('完成','Done'), 'none':('服务返回空模型列表，可以手动输入模型 ID。','No models returned; enter model IDs manually.'),
    'intro':('仅向你输入的服务地址发送密钥；不会将密钥写入文件。','Keys are sent only to your configured endpoint; never saved to files.'),
    'clear':('清空结果','Clear results'), 'language':('English','中文'),
    'show':('显示密钥','Show key'), 'notice':('直连探测不代表代理链路；HTTP(S) 测试以所选代理模式为准。','Direct probes do not test the proxy route. HTTP tests use the selected proxy mode.'),
    'modelheading':('模型列表（可多选）','Models (multi-select)'),
    'help':('地址示例：http://localhost:11434/v1 或兼容服务的 HTTPS /v1 地址','Example: http://localhost:11434/v1 or your provider HTTPS /v1 URL'),
}
class App:
    def __init__(self, root):
        self.root=root
        self.lang=0
        self.events=queue.Queue()
        self.records=[]
        self.busy=False
        self.widgets={}
        root.geometry('920x680')
        root.minsize(680,540)
        root.configure(bg='#f3f5f8')
        style=ttk.Style(root)
        style.theme_use('clam')
        style.configure('TFrame',background='#f3f5f8')
        style.configure('TLabel',background='#f3f5f8',foreground='#172a42',font=('Microsoft YaHei UI',10))
        style.configure('Title.TLabel',font=('Microsoft YaHei UI',22,'bold'))
        style.configure('TButton',padding=(10,7))
        style.configure('TCheckbutton',background='#f3f5f8')
        main=ttk.Frame(root,padding=20)
        main.pack(fill='both',expand=True)
        main.columnconfigure(1,weight=1)
        main.rowconfigure(8,weight=1)
        self.url=tk.StringVar(value='https://api.openai.com/v1')
        self.key=tk.StringVar()
        self.proxy=tk.BooleanVar(value=True)
        self.streaming=tk.BooleanVar(value=True)
        self.show_key=tk.BooleanVar(value=False)
        self.manual=tk.StringVar()
        self.prompt=tk.StringVar(value='Reply with a short hello.')
        title=ttk.Label(main,style='Title.TLabel'); self.widgets['title']=title; title.grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,12))
        self.button(main,'language',self.toggle).grid(row=0,column=2,sticky='e')
        self.label(main,'endpoint').grid(row=1,column=0,sticky='w',pady=4)
        ttk.Entry(main,textvariable=self.url).grid(row=1,column=1,columnspan=2,sticky='ew',pady=4)
        self.label(main,'key').grid(row=2,column=0,sticky='w',pady=4)
        self.key_entry=ttk.Entry(main,textvariable=self.key,show='•')
        self.key_entry.grid(row=2,column=1,sticky='ew')
        show=ttk.Checkbutton(main,variable=self.show_key,command=lambda:self.key_entry.configure(show='' if self.show_key.get() else '•'))
        self.widgets['show']=show;show.grid(row=2,column=2,sticky='w')
        self.label(main,'help',wraplength=700).grid(row=3,column=1,columnspan=2,sticky='w')
        opts=ttk.Frame(main);opts.grid(row=4,column=0,columnspan=3,sticky='ew',pady=5)
        for name,var in [('proxy',self.proxy),('stream',self.streaming)]:
            w=ttk.Checkbutton(opts,variable=var);self.widgets[name]=w;w.pack(side='left',padx=(0,16))
        self.label(main,'manual').grid(row=5,column=0,sticky='w')
        ttk.Entry(main,textvariable=self.manual).grid(row=5,column=1,columnspan=2,sticky='ew',pady=4)
        self.label(main,'prompt').grid(row=6,column=0,sticky='w')
        ttk.Entry(main,textvariable=self.prompt).grid(row=6,column=1,columnspan=2,sticky='ew',pady=4)
        actions=ttk.Frame(main);actions.grid(row=7,column=0,columnspan=3,sticky='ew',pady=8)
        for name,action in [('models',lambda:self.start('models')),('test',lambda:self.start('test')),('diag',lambda:self.start('diag')),('export',self.export),('clear',self.clear)]:
            self.button(actions,name,action).pack(side='left',padx=(0,6))
        panes=ttk.Panedwindow(main,orient='horizontal');panes.grid(row=8,column=0,columnspan=3,sticky='nsew')
        left=ttk.Frame(panes,padding=(0,0,8,0));right=ttk.Frame(panes);panes.add(left,weight=1);panes.add(right,weight=3)
        self.label(left,'modelheading').pack(anchor='w')
        self.models=tk.Listbox(left,selectmode='extended',exportselection=False,width=25,borderwidth=1,highlightthickness=0)
        self.models.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(left,command=self.models.yview);sb.pack(side='right',fill='y');self.models.configure(yscrollcommand=sb.set)
        self.label(right,'results').pack(anchor='w')
        self.output=tk.Text(right,wrap='word',state='disabled',bg='white',fg='#162c43',font=('Consolas',11),relief='flat',padx=10,pady=10)
        self.output.pack(side='left',fill='both',expand=True)
        sb2=ttk.Scrollbar(right,command=self.output.yview);sb2.pack(side='right',fill='y');self.output.configure(yscrollcommand=sb2.set)
        self.status=ttk.Label(main);self.status.grid(row=9,column=0,columnspan=3,sticky='w',pady=(8,0))
        self.label(main,'intro',wraplength=800).grid(row=10,column=0,columnspan=3,sticky='w')
        self.refresh()
        root.after(80,self.poll)

    def tr(self,name): return WORDS[name][self.lang]
    def label(self,parent,name,**kw):
        w=ttk.Label(parent,**kw);self.widgets[name]=w;return w
    def button(self,parent,name,cmd):
        w=ttk.Button(parent,command=cmd);self.widgets[name]=w;return w
    def refresh(self):
        self.root.title(self.tr('title'))
        for name,w in self.widgets.items(): w.configure(text=self.tr(name))
        self.status.configure(text=self.tr('working' if self.busy else 'ready'))
    def toggle(self): self.lang=1-self.lang;self.refresh()
    def append(self,text):
        self.output.configure(state='normal');self.output.insert('end',text+'\n');self.output.see('end');self.output.configure(state='disabled')
    def clear(self):
        if self.busy:return
        self.records.clear();self.output.configure(state='normal');self.output.delete('1.0','end');self.output.configure(state='disabled')
    def start(self,kind):
        if self.busy:return
        url,key,proxy,stream,prompt=self.url.get(),self.key.get(),self.proxy.get(),self.streaming.get(),self.prompt.get()
        names=list(dict.fromkeys([self.models.get(i) for i in self.models.curselection()]+[x.strip() for x in self.manual.get().split(',') if x.strip()]))
        if kind=='test' and not names:
            messagebox.showinfo(self.tr('title'),self.tr('select'));return
        try: client=Client(url,key,proxy)
        except Exception as e:
            messagebox.showerror(self.tr('title'),str(e));return
        self.busy=True
        for name in ('models','test','diag','clear','export'): self.widgets[name].configure(state='disabled')
        self.refresh()
        def worker():
            try:
                if kind=='models':
                    self.events.put(('models',client.models()))
                elif kind=='diag':
                    self.events.put(('diag',diagnose(client.url)))
                    try:
                        models=client.models()
                        self.events.put(('line',f'HTTP /models: OK ({len(models)} models)'))
                    except Exception as e:
                        self.events.put(('line','HTTP /models: '+client.redact(e)))
                else:
                    for model in names:
                        self.events.put(('line',f'▶ {client.redact(model)}'))
                        try:
                            result=client.chat(model,prompt,stream)
                            result['model']=client.redact(result['model'])
                            self.events.put(('result',result))
                        except Exception as e:
                            self.events.put(('result',{'model':client.redact(model),'error':client.redact(e)}))
            except Exception as e:
                self.events.put(('line','ERROR: '+client.redact(e)))
            finally:self.events.put(('done',None))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='models':
                    self.models.delete(0,'end')
                    for name in data:self.models.insert('end',name)
                    self.append(f'Models: {len(data)}' if data else self.tr('none'))
                elif kind=='diag':
                    self.append(self.tr('notice'))
                    for label,value in data:self.append(f'{label}: {value}')
                elif kind=='line':self.append(data)
                elif kind=='result':
                    self.records.append(data)
                    if 'error' in data:self.append('  FAIL: '+data['error'])
                    else:
                        ttft='N/A' if data['first_s'] is None else f"{data['first_s']:.2f}s"
                        self.append(f"  OK | stream={data['stream']} | TTFT={ttft} | total={data['total_s']:.2f}s | {data['chars_per_s']:.1f} chars/s | tokens={data['completion_tokens']}\n  {data['text']}\n")
                elif kind=='done':
                    self.busy=False
                    for name in ('models','test','diag','clear','export'):self.widgets[name].configure(state='normal')
                    self.status.configure(text=self.tr('done'))
        except queue.Empty:pass
        self.root.after(80,self.poll)
    def export(self):
        path=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json')])
        if path:
            try:
                with open(path,'w',encoding='utf-8') as f:json.dump(self.records,f,ensure_ascii=False,indent=2)
            except OSError as e:messagebox.showerror(self.tr('title'),str(e))

if __name__=='__main__':
    root=tk.Tk()
    App(root)
    root.mainloop()
