"""Multi-market anonymous 1xBet coupon maker (saves a coupon only, places nothing, no account)."""
import json,sys,urllib.request,urllib.parse,time
from match import find,find_loose,names
HOSTS=["1xbet.co.ke","1xbet.ug","1xbet.ci","1xbet.cm"]
UA={"user-agent":"Mozilla/5.0 (Linux; Android 13) Chrome/120 Mobile Safari/537.36","x-requested-with":"XMLHttpRequest","is-srv":"false","accept":"application/json"}
def req(host,path,body=None):
    h=dict(UA);h["origin"]="https://"+host;h["referer"]=f"https://{host}/en/line"
    if body is not None: h["content-type"]="application/json"
    r=urllib.request.Request(f"https://{host}{path}",data=None if body is None else json.dumps(body).encode(),headers=h)
    return json.load(urllib.request.urlopen(r,timeout=15))
def call(path,body=None,hosts=HOSTS):
    last=None
    for h in hosts:
        try: return req(h,path,body)
        except Exception as e: last=e
    raise RuntimeError(last)
# market code -> (group G, outcome type T, needs line)
M={"1":(1,1,0),"X":(1,2,0),"2":(1,3,0),"1X":(8,4,0),"12":(8,5,0),"X2":(8,6,0),
   "over":(17,9,1),"under":(17,10,1),"btts_yes":(19,180,0),"btts_no":(19,181,0),
   "h1":(2,7,1),"h2":(2,8,1)}
SWAP={"1":"2","2":"1","1X":"X2","X2":"1X","h1":"h2","h2":"h1"}
def game(gid,live=False):
    base="LiveFeed" if live else "LineFeed"
    d=call(f"/service-api/{base}/GetGameZip?id={gid}&lng=en&isSubGames=false&GroupEvents=true&countevents=3000&grMode=4&country=64&marketType=1&partner=159")
    v=d.get("Value")
    if not v: raise RuntimeError(d.get("Error"))
    return v
def outcome(v,market,line=None):
    g,t,needs=M[market]
    for grp in v.get("GE",[]):
        if grp["G"]!=g: continue
        for arr in grp["E"]:
            for x in arr:
                if x["T"]==t and (not needs or abs((x.get("P") or 0)-float(line))<1e-9): return x
    return None
def pick_of(gid,x):
    return {"GameId":gid,"Type":x["T"],"Coef":x["C"],"Param":x.get("P") or 0,"PV":None,"PlayerId":0,"Kind":3,"InstrumentId":0,"PlayersDuel":{"Team1Ids":None,"Team2Ids":None},"Seconds":0,"Price":0,"Expired":0}
def make_code(picks,live=None):
    for p in picks: p["Kind"]=1 if p.pop("_live",live) else 3
    r=call("/service-api/LiveBet/Open/SaveCoupon",{"notWait":True,"CheckCf":1,"partner":1,"Summ":500,"Vid":1,"UserId":0,"Events":picks})
    code=r.get("Value")
    if not code: raise RuntimeError(r.get("Error"))
    time.sleep(1)
    back=call("/service-api/LiveBet/Open/GetCoupon",{"Guid":code,"partner":1,"Lng":"en","Country":64})["Value"]
    return code,[(e["Opp1Eng"],e["Opp2Eng"],e["MarketName"],e["Coef"]) for e in back["Events"]]
from match import sim
def find_live(home,away,virtual=False):
    sp,extra=(85,"&virtualSports=true") if virtual else (1,"")
    best=None
    for e in call(f"/service-api/LiveFeed/Get1x2_VZip?sports={sp}&count=500&lng=en&mode=4&country=64&partner=159&getEmpty=true{extra}")["Value"]:
        a=sim(home,e.get("O1E",""));c=sim(away,e.get("O2E",""))
        if min(a,c)>=0.55 and (not best or a+c>best[0]): best=(a+c,e)
    return best
def run(slip):
    picks=[];log=[]
    for m in slip:
        mode=m.get("mode","prematch")
        b=find_live(m["home"],m["away"],mode=="virtual") if mode in("live","virtual") else find(m["home"],m["away"],m.get("date"))
        if not b:
            l=find_loose(m["home"],m["away"]) if mode=="prematch" else None
            log.append((m["home"],m["away"],"NOT FOUND"+(f" | SUGGESTION (not included, confirm): {names(l[1])} {l[1].get('LE') or l[1].get('L')} id {l[1]['I']}" if l else "")));continue
        gid=b[1]["I"];sw=len(b)>2 and b[2]
        mk=m["market"]
        if sw: mk=SWAP.get(mk,mk); log.append((m["home"],m["away"],"NOTE: home/away reversed on 1xBet, market mapped "+m["market"]+"->"+mk))
        try: x=outcome(game(gid,mode!="prematch"),mk,m.get("line"))
        except Exception as e: log.append((m["home"],m["away"],"feed error "+str(e)[:40]));continue
        if not x: log.append((m["home"],m["away"],m["market"],m.get("line"),"MARKET NOT OFFERED"));continue
        p=pick_of(gid,x);p["_live"]=mode!="prematch";picks.append(p);log.append((m["home"],m["away"],m["market"],m.get("line"),x["C"]))
    return picks,log
if __name__=="__main__":
    picks,log=run(json.load(open(sys.argv[1])))
    for l in log: print(l)
    if picks:
        code,back=make_code(picks);print("CODE",code)
        for b in back: print("  loaded:",b)
