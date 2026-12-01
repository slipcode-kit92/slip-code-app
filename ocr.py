import re,subprocess,tempfile,os,csv,io
from PIL import Image,ImageOps
DATE=re.compile(r"^\d\d-\d\d-\d\d$")
def words(path,psm="6"):
    im=Image.open(path).convert("L");w,h=im.size
    if w<1400: im=im.resize((w*2,h*2),Image.LANCZOS)
    im=ImageOps.autocontrast(im);f=tempfile.mktemp(suffix=".png");im.save(f)
    try: out=subprocess.run(["tesseract",f,"-","--psm",psm,"tsv"],capture_output=True,text=True,timeout=90).stdout
    finally: os.remove(f)
    ws=[]
    for r in csv.DictReader(io.StringIO(out),delimiter="\t",quoting=csv.QUOTE_NONE):
        t=(r.get("text") or "").strip()
        if t and r["level"]=="5": ws.append(dict(t=t,l=int(r["left"]),t0=int(r["top"]),w=int(r["width"]),h=int(r["height"])))
    return ws,im.size
def choice_of(txt):
    m=re.search(r"(\d+(?:\.\d+)?)\s*(Over|Under)",txt,re.I)
    if m: return {"market":m.group(2).lower(),"line":float(m.group(1))}
    k=txt.strip().upper().replace("5","2") if txt.strip() in("1","X","2","5","1X","X2","12","x") else None
    if k in("1","X","2","1X","X2","12"): return {"market":k,"line":None}
    return None
def tidy(s):
    t=s.split()
    while t and (len(t[0])<=1 or not re.search(r"[A-Za-z0-9]{2}",t[0])): t.pop(0)
    while t and not re.search(r"[A-Za-z0-9]{2}",t[-1]): t.pop()
    t=[x for x in t if re.search(r"[A-Za-z0-9]",x)]
    return " ".join(t)
def score(r):
    return (r["market"]!="?")*3+(len(r["home"])>2)+(len(r["away"])>2)-0.1*sum(not(c.isalnum() or c==" ") for c in r["home"]+r["away"])
def parse(path):
    allr=[]
    for p in ("4","6","11"):
        try: allr+=parse1(path,p)
        except Exception: pass
    allr.sort(key=lambda r:r["y"]);groups=[]
    for r in allr:
        if groups and abs(groups[-1][-1]["y"]-r["y"])<r["pitch"]*0.5: groups[-1].append(r)
        else: groups.append([r])
    out=[]
    for g in groups:
        b=max(g,key=score)
        b={k:v for k,v in b.items() if k not in("y","pitch")};out.append(b)
    return out
def parse1(path,psm):
    ws,(W,H)=words(path,psm)
    hdr=[w for w in ws if w["t"].lower().startswith("choices")];val=[w for w in ws if w["t"].lower().startswith("values")]
    cl=hdr[0]["l"]-20 if hdr else int(W*0.62)
    vl=val[0]["l"]-20 if val else int(W*0.85)
    dates=[w for w in ws if DATE.match(w["t"]) and w["l"]<W*0.25]
    dates.sort(key=lambda w:w["t0"])
    rows=[]
    for d in dates:
        dy=d["t0"]+d["h"]/2;lh=d["h"]
        band=[w for w in ws if dy-lh*3.3<=w["t0"]+w["h"]/2<=dy+lh*1.2]
        team=[w for w in band if W*0.2<w["l"]<cl-5 and not re.match(r"^\d\d:\d\d$",w["t"])]
        l1=[w for w in team if w["t0"]+w["h"]/2<dy-lh*0.8];l2=[w for w in team if w["t0"]+w["h"]/2>=dy-lh*0.8]
        j=lambda L:" ".join(w["t"] for w in sorted(L,key=lambda w:w["l"]))
        home,away=tidy(j(l1)),tidy(j(l2))
        ch=[w for w in band if cl<=w["l"]<vl]
        ctxt=" ".join(w["t"] for w in sorted(ch,key=lambda w:(round(w["t0"]/lh),w["l"])))
        c=choice_of(ctxt) or {"market":"?","line":None}
        dd=d["t"].split("-");rows.append({"home":home,"away":away,"date":f"20{dd[2]}-{dd[1]}-{dd[0]}",**c,"ocr_choice":ctxt,"y":dy,"pitch":lh*6})
    return rows
