import json,glob,re,sys
REPO=sys.argv[1]
idx={}
for f in glob.glob(REPO+"/items/*.json"):
    d=json.load(open(f));idx[d["internalname"]]=d
clean=lambda s:re.sub("§.","",s or "").strip()
nm=lambda i:clean(idx[i]["displayname"]) if i in idx else i.replace("_"," ").title()
RAR=[("VERY SPECIAL","vs"),("UNCOMMON","u"),("COMMON","c"),("RARE","r"),("EPIC","e"),("LEGENDARY","l"),("MYTHIC","m"),("DIVINE","d"),("SPECIAL","s")]
def rarity(i):
    for l in reversed(idx[i]["lore"]):
        L=clean(l).upper()
        for k,v in RAR:
            if k in L:return v
    return "c"
# reverse sources
SRC={}
for i,d in idx.items():
    for r in d.get("recipes",[]):
        t=r.get("type")
        if t=="drops":
            for x in r.get("drops",[]):
                tid=x["id"].split(":")[0]
                SRC.setdefault(tid,[]).append(("drop",clean(r.get("name") or d["displayname"]),x.get("chance","")))
        elif t=="npc_shop":
            tid=r["result"].split(":")[0]
            SRC.setdefault(tid,[]).append(("npc",clean(d["displayname"]).replace(" (NPC)",""),r.get("cost",[])))
        elif t=="trade":
            tid=r["result"].split(":")[0]
            SRC.setdefault(tid,[]).append(("trade",clean(d["displayname"]),r.get("cost")))
def parse_cost(c):
    out=[]
    for x in (c if isinstance(c,list) else [c]):
        if not x:continue
        k,_,q=x.partition(":");out.append((k,float(q or 1)))
    return out
def recipe(i):
    d=idx.get(i,{});R=list(d.get("recipes") or [])
    if d.get("recipe"):R.insert(0,dict(d["recipe"],type="crafting"))
    for r in R:
        t=r.get("type","crafting")
        if t=="crafting":
            tot={}
            for k in ["A1","A2","A3","B1","B2","B3","C1","C2","C3"]:
                v=r.get(k)
                if v:a,_,q=v.partition(":");tot[a]=tot.get(a,0)+float(q or 1)
            return ("craft",tot,None)
        if t=="forge":
            tot={}
            for v in r.get("inputs",[]):a,_,q=v.partition(":");tot[a]=tot.get(a,0)+float(q or 1)
            return ("forge",tot,r.get("duration"))
    return None
def reqs(i):
    d=idx[i];out=[];seen=set()
    ct=clean(d.get("crafttext",""))
    m=re.match(r"Requires:\s*(.+?)\s+([IVXL]+)$",ct)
    if m:
        name,rom=m.group(1),m.group(2);tier=roman(rom)
        if name.startswith("HotM"):out.append({"t":"hotm","lvl":int(name.split()[1]) if len(name.split())>1 else tier})
        else:out.append({"t":"colln","name":name,"tier":tier,"lbl":f"{name} {rom}"})
    elif ct.startswith("Requires: HotM"):
        out.append({"t":"hotm","lvl":int(re.findall(r"\d+",ct)[0])})
    for l in d["lore"]:
        L=clean(l)
        if "Requires" not in L:continue
        m=re.search(r"Requires (\w+) Skill (\d+)",L)
        if m:out.append({"t":"skill","k":m.group(1).lower(),"lvl":int(m.group(2))});continue
        m=re.search(r"Heart of the Mountain Tier (\d+)",L)
        if m:out.append({"t":"hotm","lvl":int(m.group(1))});continue
        m=re.search(r"Floor ([IVX]+) Completion",L)
        if m:out.append({"t":"floor","f":roman(m.group(1))});continue
        m=re.search(r"Requires (\w+) Slayer (\d+)",L)
        if m:out.append({"t":"slayer","k":{"zombie":"zombie","spider":"spider","wolf":"wolf","enderman":"enderman","blaze":"blaze","vampire":"vampire"}.get(m.group(1).lower(),m.group(1).lower()),"lvl":int(m.group(2))});continue
        m=re.search(r"Catacombs Skill (\d+)",L)
        if m:out.append({"t":"cata","lvl":int(m.group(1))});continue
        out.append({"t":"text","lbl":L.replace("❣","").strip()})
    sr=d.get("slayer_req")
    if sr:
        m=re.match(r"([A-Z]+)_(\d+)",str(sr))
        if m:out.append({"t":"slayer","k":m.group(1).lower(),"lvl":int(m.group(2))})
    res=[];
    for r in out:
        k=json.dumps(r,sort_keys=True)
        if k not in seen:seen.add(k);res.append(r)
    # dedupe hotm (keep max)
    return res
def roman(s):
    v={"I":1,"V":5,"X":10,"L":50};t=0;p=0
    for c in reversed(s):
        x=v.get(c,0);t+= -x if x<p else x;p=max(p,x)
    return t
STAT=re.compile(r"^([A-Za-z' ]+):\s*\+?([\d,.]+)")
def stats(ids):
    tot={}
    for i in ids:
        for l in idx[i]["lore"]:
            m=STAT.match(clean(l))
            if m and m.group(1).strip() not in ("Gear Score","Breaking Power","Cost","Cooldown","Mana Cost","Fuel","Mithril Powder","Gemstone Powder"):
                k=m.group(1).strip();tot[k]=tot.get(k,0)+float(m.group(2).replace(",",""))
    bp=None
    for l in idx[ids[0]]["lore"]:
        m=re.search(r"Breaking Power (\d+)",clean(l))
        if m:bp=int(m.group(1))
    s=", ".join(f"{k} +{int(v) if v==int(v) else v}" for k,v in list(tot.items())[:5])
    return (f"Breaking Power {bp}. " if bp else "")+s
def node(ids,name=None):
    ids=[i for i in ids if i in idx]
    if not ids:return None
    rec={};kind=set();dur=0;src=[];
    for i in ids:
        r=recipe(i)
        if r:
            kind.add(r[0]);dur=max(dur,r[2] or 0)
            for k,q in r[1].items():rec[k]=rec.get(k,0)+q
        else:
            for s in SRC.get(i,[]):
                if s[0]=="drop":src.append(f"Дроп: {s[1]} ({s[2]})")
                elif s[0]=="npc":src.append("Купить у "+s[1]+": "+", ".join(f"{int(q) if q==int(q) else q}× {('монет' if k=='SKYBLOCK_COIN' else nm(k))}" for k,q in parse_cost(s[2])))
                elif s[0]=="trade":src.append("Обмен у "+s[1])
    # also sources for crafted first piece (e.g. npc alternative)
    if not rec:
        for s in SRC.get(ids[0],[]):pass
    R=[]
    for i in ids:
        for r in reqs(i):
            if r not in R:R.append(r)
    # keep max per type
    best={}
    for r in R:
        key=(r["t"],r.get("k"),r.get("name"))
        if key not in best or r.get("lvl",r.get("tier",r.get("f",0)))>best[key].get("lvl",best[key].get("tier",best[key].get("f",0))):best[key]=r
    R=[r for r in best.values() if not (r["t"]=="text" and "Collection" in r["lbl"])]
    srcu=list(dict.fromkeys(src))[:4]
    how=[]
    if "forge" in kind:how.append(f"Forge, {fmt_dur(dur)}")
    if "craft" in kind:how.append("Крафт")
    how+=srcu
    reci=[]
    prev=set(ids)
    for k,q in sorted(rec.items(),key=lambda x:-x[1]):
        row=[("Монеты" if k=="SKYBLOCK_COIN" else nm(k)),int(q) if q==int(q) else q,k]
        sr=recipe(k) if k!="SKYBLOCK_COIN" else None
        if sr and not any(k.startswith(x.rsplit("_",1)[0]) for x in prev):
            parts=", ".join(f"{int(v) if v==int(v) else v}× {('монет' if a=='SKYBLOCK_COIN' else nm(a))}" for a,v in sorted(sr[1].items(),key=lambda x:-x[1])[:5])
            row.append(("Forge: " if sr[0]=="forge" else "1 шт = ")+parts+(f" ({fmt_dur(sr[2])})" if sr[0]=="forge" else ""))
        reci.append(row)
    wiki=("https://hypixelskyblock.minecraft.wiki/w/"+name.replace(" ","_")) if (name and len(ids)>1) else (idx[ids[0]].get("info") or [None])[0]
    return {"n":name or nm(ids[0]),"r":rarity(ids[0]),"ids":ids,"req":R,"rec":reci,"how":how,"st":stats(ids),"wiki":wiki}
def fmt_dur(s):
    if not s:return "мгновенно"
    h=s/3600
    return f"{int(h)} ч" if h>=1 else f"{int(s/60) or s} {'мин' if s>=60 else 'с'}"
P=["HELMET","CHESTPLATE","LEGGINGS","BOOTS"]
def setof(pref):return [f"{pref}_{p}" for p in P]
SPEC={
"mine":[("Кирка и дрель",[("lazy",None,None),("jungle",["JUNGLE_PICKAXE"],None),("drill1",["MITHRIL_DRILL_1"],None),("drill1b",["MITHRIL_DRILL_2"],None),("drill2",["TITANIUM_DRILL_1"],None),("drill2b",["TITANIUM_DRILL_2"],None),("drill2c",["TITANIUM_DRILL_3"],None),("drill2d",["TITANIUM_DRILL_4"],None),("divdrill",["DIVAN_DRILL"],None)]),
        ("Броня",[("prosp",setof("MINER_OUTFIT"),"Prospector Armor"),("glacarm",setof("GLACITE"),"Glacite Armor"),("flame",setof("FLAME_BREAKER"),"Flamebreaker Armor"),("yog",setof("ARMOR_OF_YOG"),"Armor of Yog"),("sorrow",setof("SORROW"),"Sorrow Armor"),("divan",setof("DIVAN"),"Armor of Divan")]),
        ("Зоны и HotM",[("golem",None,None),("deepcav",None,None),("hotm3",None,None),("mithril",None,None),("gem",None,None),("glacite",None,None),("hotm10",None,None)])],
"fish":[("Удочка",[("challrod",["CHALLENGE_ROD"],None),("champrod",["CHAMP_ROD"],None),("legrod",["LEGEND_ROD"],None),("seasrod",["ROD_OF_THE_SEA"],None)]),
        ("Броня",[("angler",setof("ANGLER"),"Angler Armor"),("sponge",setof("SPONGE"),"Sponge Armor"),("sharkscale",setof("SHARK_SCALE"),"Shark Scale Armor"),("diver",setof("DIVER"),"Diver's Armor"),("thunder",setof("THUNDER"),"Thunder Armor"),("magmalord",setof("MAGMA_LORD"),"Magma Lord Armor")]),
        ("Прогресс",[("fish1",None,None),("dolphin",None,None),("fish2",None,None),("fish3",None,None)])],
"farm":[("Мотыга (пример: пшеница)",[("hoe1",["THEORETICAL_HOE_WHEAT_1"],None),("hoe2",["THEORETICAL_HOE_WHEAT_2"],None),("hoe3",["THEORETICAL_HOE_WHEAT_3"],None)]),
        ("Броня",[("haymaker",setof("FARM_ARMOR"),"Haymaker Armor"),("sprout",setof("PUMPKIN"),"Sprout Armor"),("tater",setof("MELON"),"Tater Armor"),("cropie",setof("CROPIE"),"Cropie Armor"),("squash",setof("SQUASH"),"Squash Armor"),("fermento",setof("FERMENTO"),"Fermento Armor"),("helian",setof("HELIANTHUS"),"Helianthus Armor")]),
        ("Garden и Greenhouse",[("garden",None,None),("jacob",None,None),("beth",None,None),("skymart",None,None),("compost",None,None),("mut",None,None),("rose",None,None)])],
"cmb":[("Оружие",[("cleaver",["CLEAVER"],None),("super",["SUPER_CLEAVER"],None),("hyper",["HYPER_CLEAVER"],None),("aote",["ASPECT_OF_THE_END"],None),("livid",["LIVID_DAGGER"],None),("giant",["GIANT_CLEAVER"],None),("sfury",["SHADOW_FURY"],None),("hyperion",["HYPERION"],None)]),
        ("Броня",[("golemarm",setof("GOLEM_ARMOR"),"Golem Armor"),("tarantula",setof("TARANTULA"),"Tarantula Armor"),("shadowass",setof("SHADOW_ASSASSIN"),"Shadow Assassin Armor"),("primordial",setof("PRIMORDIAL"),"Primordial Armor"),("necron",setof("POWER_WITHER"),"Necron's Armor")]),
        ("Данжи",[("f13",None,None),("f45",None,None),("f6",None,None),("f7",None,None)])],
"for":[("Топор",[("treecap",["TREECAPITATOR_AXE"],None)]),("Galatea",[("galatea",None,None),("agatha",None,None),("hunt",None,None),("chapters",None,None)])],
"rift":[("Слейеры",[("revs",None,None),("orbs",None,None),("slay4",None,None),("vamp",None,None),("sven5",None,None),("t5",None,None)]),("Rift",[("rift",None,None)])]
}
SLOT={"Кирка и дрель":"Дрель","Броня":"Броня","Удочка":"Удочка","Мотыга (пример: пшеница)":"Мотыга","Оружие":"Оружие","Топор":"Топор"}
NODES={};TR={}
for b,tracks in SPEC.items():
    TR[b]=[]
    for tn,items in tracks:
        ids_out=[]
        for tid,ids,name in items:
            if ids:
                n=node(ids,name)
                if not n:print("MISSING",tid,ids,file=sys.stderr);continue
                n["slot"]=SLOT.get(tn,"");n["b"]=b;NODES[tid]=n
            ids_out.append(tid)
        TR[b].append([tn,ids_out])
print("const NEU="+json.dumps(NODES,ensure_ascii=False)+";")
print("const NEU_TRACKS="+json.dumps(TR,ensure_ascii=False)+";")
print("const NEU_DATE="+json.dumps(sys.argv[2])+";")
