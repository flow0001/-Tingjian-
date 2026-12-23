"""No live paths, stored credentials or system dialogs. Run with the isolated Python."""
from pathlib import Path
import importlib.util
from io import BytesIO
import json
import os
import secrets
import stat
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("memory", Path(__file__).resolve().parents[1]/"scripts/memory.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class VaultTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="听见-模拟 ")
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.root=self.home/"本地笔记"
        self.path=self.root/m.FILENAME
        self.key="虚构密钥"+secrets.token_hex(12)
        self.entry={"kind":"体会","text":"测试专用的原文 🌿 练习说不"}
        self.actions=[]

    def prompt(self,op,args,create):
        self.actions.append((op,create))
        return self.key

    def runop(self,op,args=None,prompt=None):
        return m.execute(self.root,op,op in m.READS,BytesIO(m.encode(args)),prompt or self.prompt)

    def init(self):
        return self.runop("add",self.entry)["id"]

    def legacy(self):
        self.root.mkdir(mode=0o700)
        self.old=[dict(self.entry,id="aaaa0001",date="2024-02-29"),
                  dict(self.entry,id="aaaa0002",date="2024-03-01",text="说不以后"),
                  dict(self.entry,id="aaaa0003",date="2024-02-14",kind="偏好",text="听完先别建议"),
                  dict(self.entry,id="aaaa0004",date="2024-01-23",kind="偏好",text="先说不确定")]
        self.path.write_bytes(m.encode({"version":1,"notes":self.old}))
        self.path.chmod(0o600)
        return self.path.read_bytes()

    def test_absent_reads_and_flags(self):
        for op in m.READS:
            self.runop(op,{"kind":"体会"})
        for op in m.READS+m.WRITES:
            with self.assertRaises(m.NoteError):
                m.execute(self.root,op,op in m.WRITES,BytesIO(b"{}"),self.prompt)
        self.assertFalse(self.root.exists())
        self.assertEqual(self.actions,[])

    def test_wrong_scope(self):
        for req in ({},{"keyword":""},{"start":"2025-02-29"},{"end":"20250503"},
                    {"start":"2025-01-01","end":"2024-02-29"},{"id":"abcd1234","kind":"体会"}):
            with self.assertRaises(m.NoteError):
                self.runop("find",req)
        for req in (dict(self.entry,text="x"*181),dict(self.entry,password="test"),dict(self.entry,text="x\ny")):
            with self.assertRaises(m.NoteError):
                self.runop("add",req)
        with self.assertRaises(m.NoteError):
            m.execute(self.root,"find",True,BytesIO(b'{"keyword":"x","keyword":"other"}'),self.prompt)
        self.assertFalse(self.root.exists())

    def test_first_save_private_and_read_only(self):
        identity=self.init()
        self.assertEqual(self.actions,[("add",True)])
        before=(self.path.read_bytes(),self.path.stat().st_mtime_ns)
        for literal in (self.entry['text'],self.key,self.entry['kind']):
            self.assertNotIn(literal.encode(),before[0])
        self.assertEqual(set(m.decode(before[0])),{'version','salt','nonce','data'})
        self.assertEqual(self.runop("find",{"id":identity})["notes"][0]["text"],self.entry["text"])
        self.assertEqual(self.runop("status"),{"count":1})
        self.assertEqual(before,(self.path.read_bytes(),self.path.stat().st_mtime_ns))
        if os.name!="nt":
            self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o600)
            self.assertEqual(stat.S_IMODE(self.root.stat().st_mode),0o700)

    def test_salt_nonce_fresh(self):
        a,b=[m.decode(m.seal([],self.key)) for _ in range(2)]
        for k in ('salt','nonce','data'):
            self.assertNotEqual(a[k],b[k])

    def test_wrong_password_and_damaged_file(self):
        self.init()
        previous=self.path.read_bytes()
        with self.assertRaises(m.NoteError):
            self.runop('clear',prompt=lambda *_: self.key+"bad")
        self.assertEqual(self.path.read_bytes(),previous)
        obj=m.decode(previous)
        raw=bytearray(m.unb64(obj['data']))
        raw[-1]^=1
        obj['data']=m.b64(raw)
        for blob in [m.encode(obj),b'{}',b'not-json']:
            self.path.write_bytes(blob)
            with self.assertRaises((m.NoteError,ValueError)):
                self.init()
            self.assertEqual(self.path.read_bytes(),blob)

    def test_cancel_and_short_password(self):
        def cancel(*_):
            raise m.NoteError("cancel")
        for prompt in (cancel,lambda *_:"short"):
            with self.assertRaises(m.NoteError):
                self.runop("add",self.entry,prompt)
            self.assertFalse(self.path.exists())
        self.init()
        before=self.path.read_bytes()
        with self.assertRaises(m.NoteError):
            self.runop("clear",prompt=cancel)
        self.assertEqual(before,self.path.read_bytes())

    def test_migrate_opt_in_and_range(self):
        old=self.legacy()
        for op in ["list","clear","add"]:
            with self.assertRaises(m.NoteError):
                self.runop(op,self.entry)
        self.assertFalse(self.actions)
        self.assertEqual(old,self.path.read_bytes())
        self.assertEqual(self.runop('migrate'),{'migrated':4})
        self.assertEqual(self.runop("list")["notes"],self.old[::-1])
        self.assertNotIn(self.entry["text"].encode(),self.path.read_bytes())
        self.assertTrue(self.runop("migrate")["already_encrypted"])
        self.assertEqual(self.runop('find',dict(keyword="说不",start="2024-02-01",end="2024-02-29",kind="体会"))['notes'],self.old[:1])
        self.assertEqual(self.runop('resume')['notes'],[self.old[3],self.old[2],self.old[1]])

    def test_failure_preserves_plaintext_source(self):
        old=self.legacy()
        with patch.object(m.os,'replace',side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.runop("migrate")
        self.assertEqual(old,self.path.read_bytes())
        self.assertFalse(list(self.root.glob('.writing-*')))

    def test_stale_writes(self):
        old=self.legacy()
        def change(*_):
            self.path.write_bytes(b"external")
            return self.key
        with self.assertRaises(m.NoteError):
            self.runop('migrate',prompt=change)
        self.assertEqual(self.path.read_bytes(),b"external")

    def test_edit_preserves_date_delete_and_dedup(self):
        self.legacy()
        self.runop('migrate')
        self.assertTrue(self.runop('add',self.entry)['unchanged'])
        new=self.runop("update",{"id":"aaaa0001","text":"另一句"})["id"]
        self.assertNotEqual(new,"aaaa0001")
        with self.assertRaises(m.NoteError):
            self.runop('delete',{"id":"aaaa0001"})
        self.assertEqual(self.runop("find",{"id":new})["notes"][0]["date"],"2024-02-29")
        self.assertEqual(self.runop("delete",{"id":new})['deleted'],1)
        self.assertEqual(self.runop("clear"),{"deleted":3})
        self.assertFalse(self.path.exists())

    def test_rekey_and_delete_last(self):
        identity=self.init()
        key2=secrets.token_hex(20)
        self.runop("rekey",prompt=lambda op,a,c:key2 if c else self.key)
        with self.assertRaises(m.NoteError):
            self.runop('list')
        self.key=key2
        self.runop("delete",{"id":identity})
        self.assertFalse(self.path.exists())

    def test_folder_rules(self):
        self.assertEqual(m.storage_dir("win32",self.home,str(self.home)),self.home/"Tingjian")
        self.assertEqual(m.storage_dir("darwin",self.home,None),self.home/"Library"/"Application Support"/"Tingjian")
        with self.assertRaises(m.NoteError):
            m.storage_dir("win32",self.home,None)
        with self.assertRaises(m.NoteError):
            m.inspect_entry(types.SimpleNamespace(st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT))

    def test_exclusive_lock(self):
        self.root.mkdir(mode=0o700)
        with m.locked(self.root):
            with self.assertRaises(OSError):
                with m.locked(self.root):
                    self.fail("second writer admitted")

    def test_hardlink_is_rejected(self):
        self.init()
        os.link(self.path,self.home/'copy')
        with self.assertRaises(m.NoteError):
            self.runop("list")

    @unittest.skipIf(os.name=="nt","POSIX modes")
    def test_private_and_symlink(self):
        self.init()
        self.path.chmod(0o644)
        with self.assertRaises(m.NoteError):
            self.runop("list")
        self.path.chmod(0o600)
        real=self.path.rename(self.home/"other")
        self.path.symlink_to(real)
        with self.assertRaises(m.NoteError):
            self.runop("clear")
        self.assertTrue(real.exists())

    @unittest.skipIf(os.name=="nt","Use the native locking tests on Windows")
    def test_simulated_windows_lock(self):
        self.root.mkdir(mode=0o700)
        calls=[]
        win=types.SimpleNamespace(locking=lambda fd,cmd,n:calls.append((cmd,n)),LK_NBLCK=2,LK_UNLCK=0)
        with patch.dict(sys.modules,msvcrt=win),patch.object(os,"name","nt"),patch.object(os,"O_BINARY",0,create=True):
            with m.locked(self.root):
                self.assertEqual(calls,[(2,1)])
            self.assertEqual(calls,[(2,1),(0,1)])

if __name__=="__main__":
    os.umask(0o077)
    unittest.main(verbosity=2)
