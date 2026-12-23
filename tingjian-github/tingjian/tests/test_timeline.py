"""Use Node WebCrypto with random non-user inputs and the actual standalone viewer functions."""
from pathlib import Path
import importlib.util
import secrets
import subprocess
import shutil
import json

root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('memory',root/'scripts/memory.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
node=shutil.which("node")
if not node:
    raise SystemExit("This test requires Node 20+ with WebCrypto")
password="虚构测试🌿"+secrets.token_hex(15)
sample="窗外的树 — </script> <b>只作文字</b> 🌿"
rows=[{"date":"2024-02-29","text":sample,"kind":"办法","id":"00000001"},
      {"date":"2024-02-01","text":"另一个月内的条目","kind":"偏好","id":"00000002"},
      {"date":"2024-03-01","text":"窗外的树","kind":"办法","id":"00000003"}]
fixture={"envelope":m.decode(m.seal(rows,password)),"key":password,"expected":sample}
page=(root/'assets/timeline.html').read_text(encoding='utf-8')
script=page.split('<script>')[1].split('</script>')[0]
assert not any(f in script for f in ['.innerHTML','fetch(','localStorage','sessionStorage','WebSocket','XMLHttpRequest','sendBeacon'])
assert "connect-src 'none'" in page
code=script.split("function resetScope()")[0]+"""
const assert=require('node:assert/strict');
(async()=>{
 const f=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
 const result=await unlockVault(f.envelope,f.key,{start:'2024-02-01',end:'2024-02-29',kind:'办法',keyword:'窗外'});
 assert.equal(result.length,1);
 assert.equal(result[0].text,f.expected);
 assert.equal(selectRows(result,{kind:'偏好'}).length,0);
 assert.equal((await unlockVault(f.envelope,f.key,{keyword:'没有匹配的条目'})).length,0);
 await assert.rejects(unlockVault(f.envelope,f.key+'bad',{}));
 await assert.rejects(unlockVault({...f.envelope,version:1},f.key,{}));
 console.log('PASS: Python vault and WebCrypto, Unicode, filters, wrong password, version checks');
})().catch(()=>{process.exitCode=1;});
"""
subprocess.run([node,'--check'],input=script.encode(),check=True)
subprocess.run([node,'-e',code],input=m.encode(fixture),check=True)
