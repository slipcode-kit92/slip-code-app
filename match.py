import json,sys,urllib.request,urllib.parse,difflib,datetime,re,unicodedata
HOSTS=["1xbet.co.ke","1xbet.ci","1xbet.ug","1xbet.cm"]
def get(path,q):
    last=None
    for h in HOSTS:
        try:
            r=urllib.request.urlopen(urllib.request.Request(f"https://{h}/service-api/LineFeed/{path}?{q}",headers={"User-Agent":"Mozilla/5.0"}),timeout=20)
            d=json.load(r)
            if d.get("Success"): return d["Value"]
        except Exception as e: last=e
    raise RuntimeError(last)
ALIAS={"man utd":"manchester united","man united":"manchester united","man city":"manchester city","spurs":"tottenham hotspur","tottenham":"tottenham hotspur","wolves":"wolverhampton wanderers","inter":"internazionale","inter milan":"internazionale","psg":"paris saint germain","atletico":"atletico madrid","bayern":"bayern munich","newcastle":"newcastle united","west ham":"west ham united","leeds":"leeds united","real":"real madrid","barca":"barcelona","ahly":"al ahly cairo","al ahly":"al ahly cairo","ahli":"al ahly cairo","zamalek sc":"zamalek","pyramids fc":"pyramids","gladbach":"borussia monchengladbach","dortmund":"borussia dortmund","leverkusen":"bayer leverkusen","milan":"ac milan","roma":"as roma","napoli":"ssc napoli","juve":"juventus"}
STOP={"fc","cf","sc","ac","afc","club","de","the","fk","sk","1","ii"}
def norm(s):
    s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z0-9 ]"," ",s.replace("-"," ").replace("&"," and "));s=" ".join(s.split())
    return ALIAS.get(s,s)
def toks(s): return [t for t in norm(s).split() if t not in STOP]
GENERIC={"real","city","united","town","rovers","athletic","sporting","al","el","dynamo","inter","borussia","atletico","racing","sport","club","manchester","madrid","london","milan","paris","sporting","cd","ud","rc","as","ss","us","borussia","olympique","saint","st","hotspur","wanderers","county","albion","villa","deportivo","sociedad"}
def sim(a,b):
    na,nb=norm(a),norm(b)
    base=difflib.SequenceMatcher(None,na,nb).ratio()
    ta,tb=set(toks(a)),set(toks(b))
    if ta==tb and ta: return 1.0
    da,db=ta-GENERIC,tb-GENERIC
    if da and db:
        # distinctive words must overlap (or one contains the other)
        if da&db or any(x in y or y in x for x in da for y in db if min(len(x),len(y))>=5):
            return max(base,0.8)
        return min(base,0.5)
    return base if base>=0.85 else min(base,0.5)
def names(e): return [e.get("O1E") or e.get("O1",""),e.get("O2E") or e.get("O2","")]
def candidates(home,away):
    seen={}
    qs=set()
    for n in (home,away):
        nn=norm(n);qs.add(nn)
        for t in toks(n):
            if len(t)>=4: qs.add(t)
    for w in list(qs)[:8]:
        try:
            for e in get("Web_SearchZip",f"text={urllib.parse.quote(w)}&lng=en&partner=159&gr=412"): seen[e["I"]]=e
        except Exception: pass
    return seen.values()
def find(home,away,date=None,league=None):
    best=None;second=0
    for e in candidates(home,away):
        n1,n2=names(e)
        a=sim(home,n1);c=sim(away,n2)
        # allow swapped order
        a2=sim(home,n2);c2=sim(away,n1);sw=False
        if min(a2,c2)>min(a,c) and min(a2,c2)>=0.6: a,c=a2,c2;sw=True
        if min(a,c)<0.6: continue
        s=(a+c)/2
        if date:
            d=datetime.datetime.utcfromtimestamp(e["S"]).strftime("%Y-%m-%d")
            if d!=date: s-=0.1
        if league and norm(league).split()[0] in norm(e.get("LE") or e.get("L","")): s+=0.1
        if not best or s>best[0]: second=best[0] if best else 0; best=(s,e,sw)
        elif s>second: second=s
    if best and second and best[0]-second<0.03: print("AMBIGUOUS match for",home,away,file=sys.stderr)
    return best
def odds(eid):
    v=get("GetGameZip",f"id={eid}&lng=en&partner=159")
    o={x["T"]:x["C"] for x in v["E"] if x["G"]==1}
    return {"1":o.get(1),"X":o.get(2),"2":o.get(3)}
if __name__=="__main__":
    for m in json.load(open(sys.argv[1])):
        b=find(m["home"],m["away"],m.get("date"))
        if not b: print(m["home"],m["away"],"-> NOT FOUND");continue
        s,e=b;t=datetime.datetime.utcfromtimestamp(e["S"]).strftime("%Y-%m-%d %H:%M UTC")
        print(f'{m["home"]} v {m["away"]} -> {names(e)} | {e.get("LE") or e.get("L")} | id {e["I"]} | {t} | conf {s:.2f}')

def find_loose(home,away):
    """Not auto-used: one team matches strongly, the other only loosely. Returned as a suggestion to confirm."""
    best=None
    for e in candidates(home,away):
        n1,n2=names(e)
        for x,y in ((n1,n2),(n2,n1)):
            a=sim(home,x);r=difflib.SequenceMatcher(None,norm(away),norm(y)).ratio()
            if a>=0.8 and r>=0.55 and (not best or a+r>best[0]): best=(a+r,e)
    return best
