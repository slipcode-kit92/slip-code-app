import json,os,time,datetime,tempfile,threading
from fastapi import FastAPI,UploadFile,File,Request
from fastapi.responses import HTMLResponse,JSONResponse
from starlette.concurrency import run_in_threadpool
import ocr,bet
from match import get
app=FastAPI()
SNAP="/tmp/snapshot.json"
cache={"t":0,"data":None}
lock=threading.Lock()
def fetch_matches():
    from concurrent.futures import ThreadPoolExecutor
    ch=bet.call("/service-api/LineFeed/GetChampsZip?sport=1&lng=en&country=64&partner=159&gr=412")["Value"]
    ids=[c["LI"] for c in ch if c.get("GC",0)>0]
    def one(i):
        for _ in range(2):
            try: return bet.call(f"/service-api/LineFeed/Get1x2_Zip?champs={i}&count=500&lng=en&mode=4&country=64&partner=159&getEmpty=true&gr=412").get("Value") or []
            except Exception: pass
        return []
    out={}
    with ThreadPoolExecutor(8) as ex:
        for v in ex.map(one,ids):
            for e in v: out[e["I"]]={"id":e["I"],"home":e.get("O1E") or e.get("O1"),"away":e.get("O2E") or e.get("O2"),"league":e.get("LE") or e.get("L"),"ts":e["S"]}
    return out
def matches():
    with lock:
        if cache["data"] is None or time.time()-cache["t"]>1800:
            cur=fetch_matches()
            old={}
            if os.path.exists(SNAP):
                try: old=json.load(open(SNAP))
                except Exception: old={}
            removed=[m for k,m in old.items() if int(k) not in cur and m["ts"]>time.time()]
            snap={str(k):v for k,v in cur.items()}
            if cur: json.dump(snap,open(SNAP,"w"))
            cache.update(t=time.time(),data=(cur,removed,old.get("_removed",[]) if False else []))
        return cache["data"]
@app.post("/api/read")
async def read(file:UploadFile=File(...)):
    b=await file.read();f=tempfile.mktemp(suffix=".img");open(f,"wb").write(b)
    try: rows=await run_in_threadpool(ocr.parse,f)
    finally: os.remove(f)
    for r in rows: r.pop("ocr_choice",None)
    return {"rows":rows}
@app.post("/api/code")
async def code(req:Request):
    rows=await req.json()
    slip=[{"home":r["home"],"away":r["away"],"date":r.get("date"),"market":r["market"],**({"line":r["line"]} if r.get("line") is not None else {})} for r in rows if r.get("market") not in(None,"?","")]
    def work():
        picks,log=bet.run(slip)
        res={"log":[list(map(str,l)) for l in log],"code":None,"loaded":[]}
        if picks:
            c,back=bet.make_code(picks);res["code"]=c;res["loaded"]=[list(map(str,b)) for b in back]
        return res
    try: return await run_in_threadpool(work)
    except Exception as e: return JSONResponse({"error":str(e)[:200]},status_code=500)
@app.get("/api/matches")
async def api_matches(q:str="",days:int=400):
    cur,removed,_=await run_in_threadpool(matches)
    lim=time.time()+days*86400;q=q.lower()
    L=sorted([m for m in cur.values() if m["ts"]<=lim and (not q or q in (m["home"] or "").lower() or q in (m["away"] or "").lower() or q in (m["league"] or "").lower())],key=lambda m:m["ts"])
    for m in L: m["when"]=datetime.datetime.utcfromtimestamp(m["ts"]+7200).strftime("%Y-%m-%d %H:%M")
    return {"count":len(L),"removed":removed[:50],"matches":L[:2500],"note":"times are Cairo (UTC+2)"}
PAGE=open(os.path.join(os.path.dirname(__file__),"page.html"),encoding="utf-8").read()
@app.get("/",response_class=HTMLResponse)
async def home(): return PAGE
