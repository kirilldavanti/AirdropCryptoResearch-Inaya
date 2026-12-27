"""V2.5.2 - local QA of manually uploaded and recovered synthetic files."""
import argparse
import struct
import zlib
import csv
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
import tempfile

ROOT=Path(__file__).resolve().parents[1]
VERSION="2.5.2"

# Standalone edition: no dependencies on the private parent project.
def safe_read(path):
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Manifest too large")
    with path.open(encoding="utf-8-sig") as file:
        return json.load(file)

def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".qa-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)

CASES={
 "ACR-INAYA-001":("test001.txt","Plain text / existing sample"),
 "ACR-INAYA-002":("test002.json","JSON / existing sample"),
 "ACR-INAYA-003":("test003.csv","CSV / existing sample"),
 "ACR-INAYA-004":("test004_unicode.txt","Unicode and multiline / new synthetic sample"),
 "ACR-INAYA-005":("test005.xml","Structured XML / synthetic sample"),
 "ACR-INAYA-006":("test006.png","Binary PNG / synthetic image"),
}
NEW_PAYLOAD="Inaya storage QA\nUnicode: café, città, 日本語, 🌱\nLine 3: 0123456789\n".encode("utf-8")
def png_fixture():
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    # 2x2 RGB image with deliberately different pixels.
    rows=b"\x00\xff\x00\x00\x00\xff\x00\x00\x00\x00\xff\xff\xff\xff"
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,2,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(rows))+chunk(b"IEND",b"")
FIXTURES={"ACR-INAYA-004":NEW_PAYLOAD,
          "ACR-INAYA-005":b'<?xml version="1.0" encoding="UTF-8"?><storageTest><purpose>XML roundtrip</purpose><value>42</value></storageTest>\n',
          "ACR-INAYA-006":png_fixture()}
MAX_FILE=10*1024*1024
SAFE={"network_access":False,"automatic_uploads":False,"automatic_transactions":False,
      "automatic_claims":False,"real_money_spending":False,
      "mainnet_reward_verified":False,"developer_application_submitted":False}

def now(): return datetime.now(timezone.utc).isoformat()

def metric(path):
    if not path.is_file() or path.is_symlink(): raise ValueError("File locale regolare richiesto")
    h=hashlib.sha256(); size=0; start=time.perf_counter()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(65536),b""):
            size+=len(chunk)
            if size>MAX_FILE: raise ValueError("File troppo grande per il test (10 MiB)")
            h.update(chunk)
    return {"size_bytes":size,"sha256":h.hexdigest(),
            "hash_seconds_local":round(time.perf_counter()-start,6)}

def manifest_path(directory): return directory/"inaya_storage_manifest_v252.json"

def load(directory):
    p=manifest_path(directory)
    if not p.exists(): return {"version":VERSION,"cases":{},"reward_observations":[]}
    d=safe_read(p)
    if not isinstance(d,dict) or d.get("version")!=VERSION or not isinstance(d.get("cases"),dict) or not isinstance(d.get("reward_observations"),list):
        raise ValueError("Registro non valido")
    for k,r in d["cases"].items():
        if k not in CASES or not isinstance(r,dict) or r.get("filename")!=CASES[k][0] or r.get("baseline_stage") not in {"POST_UPLOAD_LOCAL","PRE_UPLOAD_LOCAL"}:
            raise ValueError("Caso non valido")
        b=r.get("baseline")
        if not isinstance(b,dict) or not re.fullmatch(r"[a-f0-9]{64}",str(b.get("sha256",""))) or type(b.get("size_bytes")) is not int or not 0<=b["size_bytes"]<=MAX_FILE:
            raise ValueError("Baseline non valida")
        if not isinstance(r.get("checks"),list) or not isinstance(r.get("manual_uploads"),list): raise ValueError("Storico non valido")
        for c in r["checks"]:
            if not isinstance(c,dict) or c.get("result") not in {"MATCH","MISMATCH"} or c.get("remote_provenance_verified") is not False:
                raise ValueError("Verifica non valida")
    for r in d["reward_observations"]:
        if not isinstance(r,dict) or r.get("source")!="MANUALE_DASHBOARD_NON_VERIFICATA" or r.get("mainnet_verified") is not False:
            raise ValueError("Ricompensa non valida")
        validate_reward(r.get("uploads"),r.get("estimated_inaya"))
    return d

def mutate(directory,fn):
    directory.mkdir(parents=True,exist_ok=True)
    p=manifest_path(directory);lock=p.with_suffix(".lock")
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    os.close(fd)
    try:
        d=load(directory); out=fn(d);atomic_json(p,d);return out
    finally: lock.unlink(missing_ok=True)

def baseline_row(root,case,stage):
    filename,purpose=CASES[case]
    return {"filename":filename,"purpose":purpose,"baseline_stage":stage,
            "baseline_captured_at":now(),"baseline":metric(root/filename),
            "checks":[],"manual_uploads":[]}

def init(directory,root):
    def op(d):
        added=[]; missing=[]; existing=[]
        for k in list(CASES)[:3]:
            if k in d["cases"]: existing.append(k);continue
            if not (root/CASES[k][0]).is_file():missing.append(k);continue
            d["cases"][k]=baseline_row(root,k,"POST_UPLOAD_LOCAL");added.append(k)
        return dict(added=added,missing=missing,already_registered=existing,
                    note="Baseline acquisita dopo i caricamenti precedenti: non prova i byte all'istante di upload.")
    return mutate(directory,op)

def prepare(directory,root,k="ACR-INAYA-004"):
    # One distinct functional fixture at a time; no arbitrary batch uploads.
    if k not in FIXTURES:raise ValueError("Caso non disponibile")
    p=root/CASES[k][0]
    def op(d):
        if k in d["cases"]:raise ValueError("Caso gia preparato")
        root.mkdir(parents=True,exist_ok=True)
        if p.exists() or p.is_symlink(): raise ValueError("File gia presente: non sovrascritto")
        with p.open("xb") as f:f.write(FIXTURES[k])
        d["cases"][k]=baseline_row(root,k,"PRE_UPLOAD_LOCAL")
        return {"case":k,"file":p.name,"status":"CREATO_LOCALE_NON_CARICATO","baseline":d["cases"][k]["baseline"]}
    return mutate(directory,op)

def seconds(value):
    if value is None:return None
    if isinstance(value,bool) or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,3})?",str(value)):
        raise ValueError("Durata in secondi non valida")
    v=Decimal(str(value))
    if v>86400:raise ValueError("Durata oltre 24 ore")
    return str(v)

def record_upload(directory,case,duration=None):
    value=seconds(duration)
    def op(d):
        if case not in d["cases"]:raise ValueError("Caso non registrato")
        r=d["cases"][case]
        if r["manual_uploads"]:raise ValueError("Caricamento gia dichiarato")
        x={"recorded_at":now(),"source":"MANUALE_NON_VERIFICATA","upload_seconds_manual":value}
        r["manual_uploads"].append(x);return x
    return mutate(directory,op)

def verify(directory,root,case,recovered,duration=None):
    value=seconds(duration)
    def op(d):
        if case not in d["cases"]:raise ValueError("Caso non registrato")
        r=d["cases"][case];original=root/r["filename"]
        if recovered.resolve()==original.resolve() or (original.exists() and recovered.exists() and os.path.samefile(original,recovered)):
            raise ValueError("Selezionare il file recuperato, non l'originale")
        b=r["baseline"];got=metric(recovered)
        same=b["sha256"]==got["sha256"] and b["size_bytes"]==got["size_bytes"]
        c={"checked_at":now(),"result":"MATCH" if same else "MISMATCH",
           "recovered_size_bytes":got["size_bytes"],"recovered_sha256":got["sha256"],
           "hash_seconds_local":got["hash_seconds_local"],"recovery_seconds_manual":value,
           "remote_provenance_verified":False}
        r["checks"].append(c);return c
    return mutate(directory,op)

def validate_reward(count,amount):
    if type(count) is not int or not 0<=count<=1000000:raise ValueError("Contatore non valido")
    if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?",str(amount)): raise ValueError("Importo non valido")
    d=Decimal(str(amount))
    if d!=min(Decimal(count)*Decimal("0.01"),Decimal("0.30")):
        raise ValueError("Importo non coerente con il limite e contatore mostrati")
    return format(d,".2f")

def observe(directory,count,amount):
    a=validate_reward(count,amount)
    def op(d):
        x={"observed_at":now(),"uploads":count,"estimated_inaya":a,"source":"MANUALE_DASHBOARD_NON_VERIFICATA",
           "mainnet_verified":False}
        d["reward_observations"].append(x);return x
    return mutate(directory,op)

def report(directory):
    d=load(directory);rows=[]
    for case,r in d["cases"].items():
        last=r["checks"][-1] if r["checks"] else None
        uploaded=r["manual_uploads"][-1] if r["manual_uploads"] else None
        rows.append({"case":case,"filename":r["filename"],"purpose":r["purpose"],
                     "baseline_stage":r["baseline_stage"],"baseline_captured_at":r["baseline_captured_at"],
                     "baseline_sha256":r["baseline"]["sha256"],"baseline_size_bytes":r["baseline"]["size_bytes"],
                     "manual_upload_declared":bool(uploaded),"upload_seconds_manual":uploaded.get("upload_seconds_manual") if uploaded else None,
                     "last_check":last["result"] if last else "NOT_TESTED",
                     "recovered_sha256":last.get("recovered_sha256") if last else None,
                     "recovery_seconds_manual":last.get("recovery_seconds_manual") if last else None,
                     "checks_count":len(r["checks"]),"remote_provenance_verified":False})
    return {"version":VERSION,"generated_at":now(),"cases":rows,
            "latest_reward_observation":d["reward_observations"][-1] if d["reward_observations"] else None,
            "byte_matches":sum(r["last_check"]=="MATCH" for r in rows),
            "byte_mismatches":sum(r["last_check"]=="MISMATCH" for r in rows),**SAFE}

def persist(directory,data):
    name="inaya_storage_qa_"+datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")+"_"+uuid4().hex[:8]
    jp=directory/(name+".json");cp=directory/(name+".csv");mp=directory/(name+".md")
    atomic_json(jp,data)
    fields=["case","filename","baseline_stage","baseline_sha256","baseline_size_bytes","last_check",
            "recovered_sha256","manual_upload_declared","upload_seconds_manual","recovery_seconds_manual","checks_count"]
    with cp.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=";");w.writeheader()
        for r in data["cases"]:w.writerow({k:r.get(k) for k in fields})
    lines=["# Inaya storage QA — local comparison report","",
           "Generated: "+data["generated_at"],"",
           "Scope: local SHA-256 comparison of files selected by the tester. Uploads and recovery are manual; service provenance is not independently verified. Existing samples were registered after upload. New sample baseline is captured before manual upload.",
           "", "| Case | Format | Baseline stage | Last comparison |", "|---|---|---|---|"]
    for r in data["cases"]:
        lines.append("| "+r["case"]+" | "+r["filename"]+" | "+r["baseline_stage"]+" | "+r["last_check"]+" |")
    lines+=["","Matching samples: "+str(data["byte_matches"]),"Mismatches: "+str(data["byte_mismatches"]),
            "", "Manual timings, if provided, are end-to-end human observations, not network benchmarks.",
            "No developer application submitted and no mainnet allocation or monetary gain verified."]
    o=data["latest_reward_observation"]
    if o:lines+=["","Reported dashboard estimate (manual, not independently verified): "+o["estimated_inaya"]+" INAYA; uploads shown: "+str(o["uploads"])+"."]
    mp.write_text("\n".join(lines)+"\n",encoding="utf-8")
    return jp,cp,mp

def main():
    parser=argparse.ArgumentParser(description="V2.5.2 Inaya Storage Tester - locale")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--init",action="store_true")
    group.add_argument("--prepare",nargs="?",const="ACR-INAYA-004",choices=list(FIXTURES))
    group.add_argument("--record-upload",metavar="CASE")
    group.add_argument("--verify",nargs=2,metavar=("CASE","RECOVERED_FILE"))
    group.add_argument("--observe-reward",nargs=2,metavar=("COUNT","ESTIMATE"))
    group.add_argument("--report",action="store_true")
    parser.add_argument("--seconds",help="Durata manuale facoltativa, solo upload o verifica")
    parser.add_argument("--test-folder",type=Path,help="Cartella originali sintetici (default: InayaTest accanto a reports)")
    parser.add_argument("--reports-folder", type=Path, default=ROOT/"reports", help="Local output directory")
    a=parser.parse_args()
    if a.seconds is not None and not (a.record_upload or a.verify):parser.error("--seconds richiede --record-upload o --verify")
    try:
        d=a.reports_folder.resolve();d.mkdir(parents=True,exist_ok=True)
        root=a.test_folder or d.parent/"InayaTest"
        if a.init:out=init(d,root)
        elif a.prepare:out=prepare(d,root,a.prepare)
        elif a.record_upload:out=record_upload(d,a.record_upload,a.seconds)
        elif a.verify:out=verify(d,root,a.verify[0],Path(a.verify[1]),a.seconds)
        elif a.observe_reward:out=observe(d,int(a.observe_reward[0]),a.observe_reward[1])
        else:
            out=report(d);paths=persist(d,out)
            print("Casi:",len(out["cases"]),"| MATCH:",out["byte_matches"],"| MISMATCH:",out["byte_mismatches"])
            for p in paths:print(p)
            return 0
        print(json.dumps(out,indent=2));return 1 if out.get("result")=="MISMATCH" else 0
    except (OSError,ValueError,TypeError,KeyError):
        print("Operazione non completata: verificare percorso, registro, ID e parametri. Nessuna transazione.");return 2

if __name__=="__main__":raise SystemExit(main())
