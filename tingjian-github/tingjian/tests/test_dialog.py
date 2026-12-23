"""Optional local UI smoke test. A real Tk window runs briefly with disposable fictional input."""
from pathlib import Path
import importlib.util
import tkinter as tk
from tkinter import ttk
import secrets
from unittest.mock import patch
import io, os, tempfile

spec=importlib.util.spec_from_file_location('memory',Path(__file__).resolve().parents[1]/'scripts/memory.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
original=tk.Tk.mainloop
fake=secrets.token_hex(12)
observed=[]

def children(w):
    for item in w.winfo_children():
        yield item
        yield from children(item)

def drive(app, *args):
    def fill():
        entries=[widget for widget in children(app) if isinstance(widget,ttk.Entry)]
        buttons=[widget for widget in children(app) if isinstance(widget,ttk.Button)]
        assert all(w.cget('show')=='●' for w in entries)
        observed.append(len(entries))
        if len(observed)==3:
            buttons[0].invoke()
        else:
            for item in entries:
                item.insert(0,fake)
            buttons[-1].invoke()
    app.after(180,fill)
    app.after(2500,app.quit)
    original(app,*args)

os.umask(0o077)
with tempfile.TemporaryDirectory(prefix='tingjian-demo-') as tmp, patch.object(tk.Tk,'mainloop',drive):
    root=Path(tmp)/"笔记演示"
    record={"kind":"偏好","text":"窗口自测用虚构记录"}
    saved=m.execute(root,'add',False,io.BytesIO(m.encode(record)))
    assert saved['saved'] and m.execute(root,'status',True,None)['count']==1
    try:
        m.execute(root,'clear',False,None)
    except m.NoteError:
        pass
    else:
        raise AssertionError('Expected cancel')
    assert observed==[2,1,1] and (root/m.FILENAME).is_file()
print("PASS: local GUI created, unlocked and cancelled a fictional vault")
