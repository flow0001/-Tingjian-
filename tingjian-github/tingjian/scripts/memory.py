#!/usr/bin/env python3
"""Tingjian local vault. Use Python 3.11+ with Tk and cryptography."""
import argparse
import base64
import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import tempfile
import time
import unicodedata

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

FILENAME = "notes.json"
KINDS = ("偏好", "线索", "体会", "办法")
READS = ("resume", "list", "find", "status")
WRITES = ("add", "update", "delete", "clear", "migrate", "rekey")
VERSION = 3
AAD = b"Tingjian/v3/AES-256-GCM/PBKDF2-SHA256/600000"
ROUNDS = 600000
MAX_BYTES = 16 * 1024 * 1024


class NoteError(Exception):
    pass


def require(condition, message="请求格式不正确，未执行。"):
    if not condition:
        raise NoteError(message)


def storage_dir(platform, home, local):
    if platform == "win32":
        require(local and Path(local).is_absolute(), "无法定位 Windows 本地应用目录。")
        return Path(local) / "Tingjian"
    require(platform == "darwin", "本版本的记忆功能支持 macOS 和 Windows。")
    return Path(home) / "Library" / "Application Support" / "Tingjian"


def check_text(value):
    require(isinstance(value, str) and 0 < len(value) <= 180 and value == value.strip()
            and all(unicodedata.category(c) not in {"Cc", "Cs", "Zl", "Zp"} for c in value),
            "请使用 1 至 180 字的单行文字，首尾不要留空。")


def check_id(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{8}", value))


def check_date(value):
    try:
        if isinstance(value, str) and datetime.date.fromisoformat(value).isoformat() == value:
            return
    except ValueError:
        pass
    raise NoteError("日期须为有效的 YYYY-MM-DD。")


def pairs(items):
    result = dict(items)
    require(len(result) == len(items), "请求或数据中有重复字段，已停止。")
    return result


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def payload_for(op, stream):
    if op not in ("add", "update", "delete", "find"):
        return {}
    data = stream.read(4097)
    require(len(data) <= 4096)
    payload = decode(data)
    require(type(payload) is dict)
    keys = set(payload)
    if op == "find":
        require(keys == {"id"} or (keys and keys <= {"kind", "keyword", "start", "end"}))
        for key in ("start", "end"):
            if key in payload:
                check_date(payload[key])
        if "start" in payload and "end" in payload:
            require(payload["start"] <= payload["end"], "开始日期不能晚于结束日期。")
    elif op == "update":
        require(keys in ({"id", "text"}, {"id", "kind", "text"}))
    elif op == "add":
        require(keys == {"kind", "text"})
    else:
        require(keys == {"id"})
    if "id" in payload:
        check_id(payload["id"])
    if "kind" in payload:
        require(payload["kind"] in KINDS)
    if "text" in payload:
        check_text(payload["text"])
    if "keyword" in payload:
        check_text(payload["keyword"])
    return payload


def validate(notes, legacy=False):
    require(type(notes) is list)
    seen = set()
    required = {"id", "kind", "date", "text"}
    for row in notes:
        require(type(row) is dict and (set(row) == required or
                                       (not legacy and set(row) == required | {"updated"})))
        check_id(row["id"])
        require(row["id"] not in seen and row["kind"] in KINDS)
        seen.add(row["id"])
        check_text(row["text"])
        check_date(row["date"])
        if "updated" in row:
            check_date(row["updated"])
    return notes


def b64(data):
    return base64.b64encode(data).decode("ascii")


def unb64(value):
    require(isinstance(value, str))
    result = base64.b64decode(value, validate=True)
    require(b64(result) == value)
    return result


def aead(password, salt):
    require(isinstance(password, str) and 0 < len(password) <= 512, "已取消，未更改记录。")
    return AESGCM(hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ROUNDS, 32))


def seal(notes, password):
    require(12 <= len(password) <= 512 and password.strip(), "请使用至少 12 个字符的独立长密码。")
    data = encode(validate(notes))
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    cipher = aead(password, salt)
    blob = cipher.encrypt(nonce, data, AAD)
    require(cipher.decrypt(nonce, blob, AAD) == data, "加密校验未通过。")
    result = encode({"version": VERSION, "salt": b64(salt), "nonce": b64(nonce), "data": b64(blob)})
    require(len(result) <= MAX_BYTES, "记忆库过大，未保存。")
    return result


def unseal(envelope, password):
    require(type(envelope) is dict and set(envelope) == {"version", "salt", "nonce", "data"}
            and envelope["version"] == VERSION, "无法识别加密格式。")
    salt, nonce, blob = (unb64(envelope[k]) for k in ("salt", "nonce", "data"))
    require(len(salt) == 16 and len(nonce) == 12 and len(blob) >= 16)
    try:
        plain = aead(password, salt).decrypt(nonce, blob, AAD)
    except InvalidTag:
        raise NoteError("密码不匹配或文件已损坏。原文件未被改写。") from None
    return validate(decode(plain))


def purpose(op, args):
    labels = {"status":"仅查看记录条数", "resume":"读取最近两条偏好和一条其他记录",
              "list":"读取全部摘要到当前对话", "find":"读取符合下列条件的摘要到当前对话",
              "add":"新增一条摘要", "update":"替换指定摘要", "delete":"删除指定摘要",
              "clear":"永久清空本机听见笔记库", "migrate":"将旧明文笔记原位升级为加密文件",
              "rekey":"更换整个笔记库的密码"}
    names = {"text":"原文", "kind":"类别", "keyword":"关键词", "start":"开始",
             "end":"结束", "id":"编号"}
    return labels[op] + "".join("\n" + names[k] + "  " + str(v) for k,v in args.items())


def dialog(op, args, create):
    """Native, interactive only. No secrets from CLI arguments, stdin, files or environment."""
    try:
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
    except Exception:
        raise NoteError("无法打开本机密码窗口。请在有图形桌面的 Python 3.11+ 环境中使用 Tk。") from None
    result = []
    try:
        root.title("听见 · 加密记忆")
        root.resizable(False, False)
        body = ttk.Frame(root, padding=22)
        body.grid()
        ttk.Label(body, text=purpose(op, args), wraplength=375, justify="left").grid(sticky="w")
        if create:
            msg = "设置独立长密码，至少 12 个字符。请妥善保管，遗失后无法找回。"
        else:
            msg = "输入本机记忆密码以确认本次操作。请勿将密码发到聊天中。"
        ttk.Label(body, text=msg, wraplength=375, justify="left").grid(sticky="w", pady=(16,5))
        entries = []
        for i in range(2 if create else 1):
            if i:
                ttk.Label(body, text="再次输入新密码").grid(sticky="w", pady=(10,4))
            entry = ttk.Entry(body, show="●", width=36, exportselection=False)
            entry.grid(sticky="ew")
            entries.append(entry)
        feedback = ttk.Label(body, text="")
        feedback.grid(sticky="w", pady=(5,10))
        buttons = ttk.Frame(body)
        buttons.grid(sticky="e")

        def finish(event=None):
            password = entries[0].get()
            if create and password != entries[1].get():
                feedback.configure(text="两次输入不一致。")
                return
            if not password.strip() or len(password)>512 or (create and len(password)<12):
                feedback.configure(text="请检查密码长度。新密码至少 12 个字符，最多 512 个。")
                return
            result.append(password)
            root.quit()

        root.protocol("WM_DELETE_WINDOW", root.quit)
        root.bind("<Escape>", lambda e: root.quit())
        root.bind("<Return>", finish)
        ttk.Button(buttons, text="取消", command=root.quit).pack(side="left")
        ttk.Button(buttons, text="确认清空" if op=="clear" else "确认", command=finish).pack(side="left")
        root.update_idletasks()
        root.geometry("+%d+%d" % (max(0,(root.winfo_screenwidth()-root.winfo_reqwidth())//2),
                                 max(0,(root.winfo_screenheight()-root.winfo_reqheight())//3)))
        root.lift()
        entries[0].focus_set()
        root.after(180000, root.quit)
        root.mainloop()
    finally:
        root.destroy()
    require(result, "已取消或超时，未更改记录。")
    return result[0]


def inspect_entry(info, directory=False):
    require(not getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "不使用重解析点。")
    kind_ok = stat.S_ISDIR(info.st_mode) if directory else (
        stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    require(kind_ok, "仅访问独立的本地目录和常规文件。")
    if os.name != "nt":
        require(info.st_uid == os.getuid() and not info.st_mode & 0o077, "请检查笔记库的归属与访问权限。")


def check_entry(path, directory=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    inspect_entry(info, directory)
    return info


@contextlib.contextmanager
def locked(root):
    # POSIX locks the directory as in v2. Windows locks one byte of an empty sidecar.
    info = check_entry(root, True)
    require(info is not None)
    if os.name == "nt":
        import msvcrt
        lock = root / ".tingjian.lock"
        check_entry(lock)
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_BINARY, 0o600)
        try:
            inspect_entry(os.fstat(fd))
            check_entry(lock)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            try:
                yield
            finally:
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(fd)
    else:
        import fcntl
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            require(os.path.samestat(info, os.fstat(fd)))
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)


def raw_file(path):
    info = check_entry(path)
    if info is None:
        return None
    flags = os.O_RDONLY | getattr(os,"O_NOFOLLOW",0) | getattr(os,"O_NONBLOCK",0) | getattr(os,"O_BINARY",0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        actual = os.fstat(handle.fileno())
        inspect_entry(actual)
        require(os.path.samestat(actual, info), "记录文件已变化。")
        raw = handle.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "记忆库过大。")
    return raw


def replace(path, blob):
    # No plaintext staging. Close handles before replacement, including on Windows.
    handle = tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".writing-", delete=False)
    stage = Path(handle.name)
    try:
        with handle:
            handle.write(blob)
            handle.flush()
            os.fsync(handle.fileno())
        require(raw_file(stage) == blob, "写入校验失败，保留原文件。")
        check_entry(path)
        os.replace(stage, path)
    finally:
        stage.unlink(missing_ok=True)


def query(notes, op, args):
    recent = notes[::-1]
    if op == "status":
        return {"count":len(notes)}
    if op == "resume":
        prefs = [r for r in recent if r["kind"]=="偏好"][:2]
        line = [r for r in recent if r["kind"]!="偏好"][:1]
        return {"notes":prefs + line}
    if op == "find":
        recent = [n for n in recent if
                  all(n[key]==args[key] for key in ("kind","id") if key in args)
                  and args.get("start","0001-01-01") <= n["date"] <= args.get("end","9999-12-31")
                  and args.get("keyword","").casefold() in n["text"].casefold()]
    return {"notes":recent}


def mutate(notes, op, args):
    if op == "clear":
        count = len(notes)
        notes.clear()
        return {"deleted":count}
    old = None
    if op in ("update", "delete"):
        old = next((n for n in notes if n["id"] == args["id"]), None)
        require(old is not None, "找不到目标，可能已被改动。")
        if op == "delete":
            notes.remove(old)
            return {"deleted":1,"id":old["id"]}
    kind = args.get("kind") or old["kind"]
    duplicate = next((n for n in notes if (n["kind"],n["text"]) == (kind,args["text"])), None)
    if duplicate:
        require(not old or old == duplicate, "内容已另存，未更改。")
        return {"unchanged":True,"id":duplicate["id"]}
    new_id = secrets.token_hex(4)
    while any(n["id"] == new_id for n in notes):
        new_id = secrets.token_hex(4)
    today = datetime.date.today().isoformat()
    record = {"id":new_id, "kind":kind, "text":args["text"], "date":today}
    if old:
        notes.remove(old)
        record.update(date=old["date"], updated=today)
    notes.append(record)
    return {"saved":True,"id":new_id}


def operate(root, op, args, prompt):
    if check_entry(root,True) is None:
        if op != "add":
            if op in READS:
                return query([],op,args)
            if op == "clear":
                return {"deleted":0}
            raise NoteError("没有可操作的笔记库。")
        root.mkdir(mode=0o700,exist_ok=True)
    path = root / FILENAME
    with locked(root):
        original = raw_file(path)
        if original is None:
            if op in READS:
                return query([], op, args)
            if op == "clear":
                return {"deleted":0}
            require(op=="add", "没有可操作的记录。")
            notes = []
            password = prompt(op,args,True)
        else:
            obj = decode(original)
            require(isinstance(obj,dict))
            if obj.get("version") == 1:
                require(op == "migrate", "检测到旧版明文库。尚未迁移，未显示或修改内容。请单独授权本机加密迁移。")
                require(set(obj)=={"version","notes"})
                notes = validate(obj["notes"],legacy=True)
                password = prompt(op,args,True)
            else:
                require(obj.get("version")==VERSION, "不支持此文件格式。")
                if op=="migrate":
                    return {"already_encrypted": True}
                password = prompt(op,args,False)
                notes = unseal(obj,password)
        if op in READS:
            return query(notes,op,args)
        if op=="migrate":
            result = {"migrated":len(notes)}
        elif op=="rekey":
            password = prompt(op,args,True)
            result = {"rekeyed": True}
        else:
            result = mutate(notes,op,args)
            if result.get("unchanged"):
                return result
        require(raw_file(path) == original, "文件已被其他程序改动，未写入。")
        if op in ("clear","delete") and not notes:
            path.unlink()
        else:
            blob = seal(notes,password)
            require(unseal(decode(blob),password)==notes, "加密校验失败。")
            replace(path,blob)
        return result


def execute(root, op, requested, stream, prompt=dialog):
    require(op in READS + WRITES and requested == (op in READS), "授权类型不符。")
    return operate(root,op,payload_for(op,stream),prompt)


def main():
    parser = argparse.ArgumentParser(description="听见 · 本机加密摘要",allow_abbrev=False)
    parser.add_argument("action",choices=READS+WRITES)
    flags = parser.add_mutually_exclusive_group(required=True)
    flags.add_argument("--requested", action="store_true")
    flags.add_argument("--approved", action="store_true")
    options = parser.parse_args()
    root = storage_dir(sys.platform, Path.home(), os.environ.get("LOCALAPPDATA"))
    return execute(root, options.action, options.requested, sys.stdin.buffer)


if __name__=="__main__":
    os.umask(0o077)
    try:
        response = main()
        sys.stdout.buffer.write(encode({"ok":True,**response}) + b"\n")
    except Exception as exc:
        # Diagnostics never include untrusted arguments, stored text, keys, or private file paths.
        error = str(exc) if isinstance(exc,NoteError) else "未能完成操作，请检查本机权限、文件或是否有待处理的密码窗口。"
        sys.stderr.buffer.write(encode({"ok":False,"error":error}) + b"\n")
        sys.exit(1)
