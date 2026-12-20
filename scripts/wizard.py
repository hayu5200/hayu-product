"""Pick a local folder, then inspect the proposed install before confirming."""
from pathlib import Path
from threading import Thread
from concurrent.futures import Future
import tkinter as tk
import modules
from tkinter import filedialog, messagebox, ttk


def launch(args, values, plan, install, pending):
    window = tk.Tk()
    window.title("Hayu Product · 创建本地项目")
    window.minsize(700,600)
    window.columnconfigure(0,weight=1)
    window.rowconfigure(0,weight=1)
    box=ttk.Frame(window,padding=(24,16))
    box.grid(sticky="nsew")
    box.columnconfigure(1,weight=1)
    box.rowconfigure(10,weight=1)
    path = tk.StringVar(value=args.parent or "")
    name = tk.StringVar(value=args.name or "")
    fields = {k:tk.StringVar(value=" ".join(values.get(k,"").splitlines())) for k in ("目标","范围","禁止","暂缓","验收")}
    heading = ttk.Label(box,text="Hayu   /   新建项目",font=("Microsoft YaHei",17,"bold"))
    heading.grid(row=0,columnspan=3,sticky="w",pady=(0,15))
    def browse():
        folder = filedialog.askdirectory(parent=window,title="选择存放新项目的父目录",mustexist=True)
        if folder:
            path.set(folder)
    for i,(label,var) in enumerate([("存放位置",path),("项目名称",name),*fields.items()],1):
        ttk.Label(box,text=label).grid(row=i,column=0,sticky="w",pady=5,padx=(0,14))
        ttk.Entry(box,textvariable=var).grid(row=i,column=1,columnspan=1 if i==1 else 2,sticky="ew",pady=5)
    ttk.Button(box,text="浏览…",command=browse).grid(row=1,column=2,padx=(8,0))
    target=ttk.Label(box,wraplength=580,foreground="#24614e")
    target.grid(row=9,columnspan=3,sticky="w",pady=8)
    view=tk.Text(box,height=6,width=69,wrap="word",padx=12,pady=10,relief="flat",bg="#eef3f1",fg="#173e33")
    view.grid(row=10,columnspan=3,sticky="nsew")
    scroll=ttk.Scrollbar(box,command=view.yview)
    scroll.grid(row=10,column=3,sticky="ns")
    view["yscrollcommand"]=scroll.set
    bar=ttk.Frame(box)
    bar.grid(row=11,columnspan=3,sticky="e",pady=(16,0))
    ttk.Button(bar,text="取消",command=window.destroy).pack(side="left",padx=10)
    def display(s):
        view.config(state="normal")
        view.delete("1.0","end")
        view.insert("end",s)
        view.config(state="disabled")
    group = ttk.LabelFrame(box, text="项目基础（必装）  ·  规则、文档、进度、本地检查和 Git", padding=(10,6))
    group.grid(row=8,columnspan=3,sticky="ew",pady=(6,0))
    initial = modules.resolve(getattr(args, "modules", None))
    choices = {key: tk.BooleanVar(value=key in initial) for key in modules.LABELS}
    def selection():
        return modules.resolve({key for key, var in choices.items() if var.get()})
    def preset(full):
        for var in choices.values():
            var.set(full)
        reset()
    buttons = {}
    for i,(key,label) in enumerate(modules.LABELS.items()):
        button = ttk.Checkbutton(group, text=label, variable=choices[key], command=lambda: reset())
        button.grid(row=i//3, column=i%3, sticky="w", padx=(0,14), pady=2)
        buttons[key] = button
    group.columnconfigure(3, weight=1)
    for i,(label,full) in enumerate([("只装基础",False),("全部选择",True)]):
        ttk.Button(group,text=label,command=lambda value=full: preset(value)).grid(row=i,column=4)
    revision = 0
    def reset(*_):
        nonlocal revision
        revision += 1
        selected = selection()
        needs_pool = bool(selected.intersection(modules.REQUIRES))
        choices["backlog"].set("backlog" in selected)
        buttons["backlog"].config(state="disabled" if needs_pool else "normal")
        downloads = modules.missing(selected)
        target.config(text=str(Path(path.get())/name.get()) if path.get() else "请选择已有父目录，安装时会新建项目文件夹。")
        note = "版本迭代和启动访谈需要需求池，选择任一项会自动勾选。"
        if downloads and modules.local_only():
            note += "\n请下载到 assets 文件夹：" + "、".join(k+".zip" for k in downloads)
        elif downloads:
            note += "\n将从 GitHub 下载并校验：" + "、".join(modules.LABELS[k] for k in downloads)
        display(note + "\n只创建本地仓库，不上传文件。留空的启动信息标为待确认。")
        action.config(state="normal",text="下载并预览" if downloads and not modules.local_only() else "预览安装",command=preview)
    def preview():
        data=values.copy()
        for k,v in fields.items():
            if v.get().strip()!=" ".join(values.get(k,"").splitlines()):
                data[k]=v.get().strip()
        data={k:v for k,v in data.items() if v}
        selected = selection()
        current = revision
        parent, project = path.get(), name.get()
        action.config(state="disabled",text="正在准备…")
        if modules.missing(selected) and not modules.local_only():
            future = Future()
            def prepare():
                try:
                    future.set_result(plan(parent,project,data,selected,True))
                except Exception as exc:
                    future.set_exception(exc)
            def poll():
                if current != revision:
                    return
                if future.done():
                    show_preview(future.result,data,selected)
                else:
                    window.after(100,poll)
            Thread(target=prepare,daemon=True).start()
            poll()
        else:
            show_preview(lambda: plan(parent,project,data,selected),data,selected)
    def show_preview(result_fn,data,selected):
        try:
            dest,files=result_fn()
        except Exception as exc:
            reset()
            messagebox.showwarning("无法预览",str(exc),parent=window)
            return
        target.config(text=str(dest))
        display(modules.describe(selected)+"\n即将创建 %s 个文件和本地 Git 仓库。\n%s\n\n%s\n\n%s" % (
            len(files), pending(data), files["docs/product/启动.md"].decode(), "\n".join(sorted(files))))
        def confirm():
            action.config(state="disabled")
            try:
                result=install(str(dest.parent),dest.name,data,selected,True)
            except Exception as exc:
                action.config(state="normal")
                messagebox.showerror("安装未完成",str(exc),parent=window)
                return
            print(result,flush=True)
            messagebox.showinfo("项目已创建",result,parent=window)
            window.destroy()
        action.config(state="normal",text="开始安装",command=confirm)
    action=ttk.Button(bar)
    action.pack(side="left")
    for v in [name,path,*fields.values()]:
        v.trace_add("write",reset)
    reset()
    window.mainloop()
