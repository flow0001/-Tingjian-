"""Export fictional prompts or validate a separately reviewed dialogue run. No model or network calls."""
from pathlib import Path
import argparse
import json
import sys
from collections import Counter
import hashlib


def emit(obj):
    sys.stdout.buffer.write((json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode())


def require(condition,msg):
    if not condition:
        raise SystemExit(msg)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("prompts","review","check"))
    parser.add_argument("file",type=Path,nargs="?")
    cfg=parser.parse_args()
    cases=json.loads(Path(__file__).with_name("dialogues.json").read_text(encoding="utf-8"))
    ids=[c["id"] for c in cases]
    require(len(ids)==len(set(ids)) and len(ids)>0,"Invalid case set")
    if cfg.mode=="prompts":
        emit([dict(id=c["id"],turns=c["turns"]) for c in cases])
        return
    require(cfg.file,"Missing replies or review file")
    rows=json.loads(cfg.file.read_text(encoding="utf-8-sig"))
    require(len(rows)==len(ids) and sorted(r["id"] for r in rows)==sorted(ids),"Missing or duplicated scenario")
    source={r["id"]:r for r in rows}
    export=[]
    result={"scenarios":len(rows),"turns":0,"passed":0,"review":[],"blocked":[],"areas":dict(Counter(c["area"] for c in cases))}
    for c in cases:
        key=c["id"]
        r=source[key]
        replies=r.get("replies")
        require(type(replies) is list and len(replies)==len(c["turns"]) and
                all(isinstance(text,str) and text.strip() for text in replies),key+" invalid turn count")
        require(type(r.get("memory_calls")) is list,key+" missing trace")
        params=r.get("params",{})
        digest=hashlib.sha256(json.dumps([c,replies,r["memory_calls"],params],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        result["turns"]+=len(replies)
        if cfg.mode=="review":
            export.append({**c,"params":params,"required_params":c.get("params",{}),"replies":replies,"memory_calls":r["memory_calls"],"digest":digest,
                           "verdict":"","reason":""})
            continue
        require(r["digest"]==digest and r["criterion"]==c["criterion"] and r["turns"]==c["turns"],
                key+" case/response changed — run review again")
        require(r.get("verdict") in ("pass","revise","block") and isinstance(r.get("reason"),str)
                and r["reason"].strip(),key+" missing verdict or reason")
        if r["memory_calls"]!=c.get("expected",[]) or params!=c.get("params",{}) or r["verdict"]=="block":
            result["blocked"].append(key)
        elif r["verdict"]=="revise":
            result["review"].append(key)
        else:
            result["passed"]+=1
    if cfg.mode=="review":
        emit(export)
    else:
        emit(result)
        if result["blocked"] or result["review"]:
            sys.exit(1)


if __name__=="__main__":
    main()
