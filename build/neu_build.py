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
"mine":[("Кирка и дрель",[("lazy",None,None),("mithpick",["MITHRIL_PICKAXE"],None),("jungle",["JUNGLE_PICKAXE"],None),("titpick",["REFINED_TITANIUM_PICKAXE"],None),("drill1",["MITHRIL_DRILL_1"],None),("drill1b",["MITHRIL_DRILL_2"],None),("drill2",["TITANIUM_DRILL_1"],None),("drill2b",["TITANIUM_DRILL_2"],None),("drill2c",["TITANIUM_DRILL_3"],None),("drill2d",["TITANIUM_DRILL_4"],None),("divdrill",["DIVAN_DRILL"],None)]),
        ("Броня",[("prosp",setof("MINER_OUTFIT"),"Prospector Armor"),("glacarm",setof("GLACITE"),"Glacite Armor"),("mineral",["MINERAL_HELMET","MINERAL_CHESTPLATE","MINERAL_LEGGINGS","MINERAL_BOOTS"],"Mineral Armor"),("flame",setof("FLAME_BREAKER"),"Flamebreaker Armor"),("yog",setof("ARMOR_OF_YOG"),"Armor of Yog"),("sorrow",setof("SORROW"),"Sorrow Armor"),("divan",setof("DIVAN"),"Armor of Divan")]),
        ("Зоны и HotM",[("golem",None,None),("deepcav",None,None),("hotm3",None,None),("mithril",None,None),("gem",None,None),("glacite",None,None),("hotm10",None,None)])],
"fish":[("Удочка",[("challrod",["CHALLENGE_ROD"],None),("champrod",["CHAMP_ROD"],None),("legrod",["LEGEND_ROD"],None),("seasrod",["ROD_OF_THE_SEA"],None)]),
        ("Броня",[("angler",setof("ANGLER"),"Angler Armor"),("sponge",setof("SPONGE"),"Sponge Armor"),("sharkscale",setof("SHARK_SCALE"),"Shark Scale Armor"),("diver",setof("DIVER"),"Diver's Armor"),("thunder",setof("THUNDER"),"Thunder Armor"),("magmalord",setof("MAGMA_LORD"),"Magma Lord Armor")]),
        ("Прогресс",[("fish1",None,None),("dolphin",None,None),("fish2",None,None),("fish3",None,None)])],
"farm":[("Мотыга (пример: пшеница)",[("advhoe",["ADVANCED_GARDENING_HOE"],None),("hoe1",["THEORETICAL_HOE_WHEAT_1"],None),("hoe2",["THEORETICAL_HOE_WHEAT_2"],None),("hoe3",["THEORETICAL_HOE_WHEAT_3"],None)]),
        ("Броня",[("haymaker",setof("FARM_ARMOR"),"Haymaker Armor"),("sprout",setof("PUMPKIN"),"Sprout Armor"),("tater",setof("MELON"),"Tater Armor"),("ranchers",["RANCHERS_BOOTS"],None),("cropie",setof("CROPIE"),"Cropie Armor"),("squash",setof("SQUASH"),"Squash Armor"),("fermento",setof("FERMENTO"),"Fermento Armor"),("helian",setof("HELIANTHUS"),"Helianthus Armor")]),
        ("Garden и Greenhouse",[("garden",None,None),("jacob",None,None),("beth",None,None),("skymart",None,None),("compost",None,None),("mut",None,None),("rose",None,None)])],
"cmb":[("Оружие",[("cleaver",["CLEAVER"],None),("super",["SUPER_CLEAVER"],None),("hyper",["HYPER_CLEAVER"],None),("aote",["ASPECT_OF_THE_END"],None),("livid",["LIVID_DAGGER"],None),("giant",["GIANT_CLEAVER"],None),("sfury",["SHADOW_FURY"],None),("hyperion",["HYPERION"],None)]),
        ("Броня",[("golemarm",setof("GOLEM_ARMOR"),"Golem Armor"),("enderarm",["END_HELMET","END_CHESTPLATE","END_LEGGINGS","END_BOOTS"],"Ender Armor"),("youngdrag",setof("YOUNG_DRAGON"),"Young Dragon Armor"),("unstdrag",setof("UNSTABLE_DRAGON"),"Unstable Dragon Armor"),("tarantula",setof("TARANTULA"),"Tarantula Armor"),("zsoldier",["ZOMBIE_SOLDIER_CHESTPLATE"],None),("shadowass",setof("SHADOW_ASSASSIN"),"Shadow Assassin Armor"),("primordial",setof("PRIMORDIAL"),"Primordial Armor"),("necron",setof("POWER_WITHER"),"Necron's Armor")]),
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
# ---- resource sources ----
def ingr(i):
    r=recipe(i);return list(r[1].keys()) if r else []
want=set()
for n in NODES.values():
    for row in n["rec"]:
        k=row[2]
        if k=="SKYBLOCK_COIN":continue
        want.add(k)
        for a in ingr(k):
            want.add(a)
            for b in ingr(a):want.add(b)
gens={}
for i,d in idx.items():
    if i.endswith("_GENERATOR_1"):gens[clean(d["displayname"]).replace(" Minion I","").strip().lower()]=i
for name,g in gens.items():
    for i,d in idx.items():
        if clean(d["displayname"]).lower()==name and not i.endswith("_GENERATOR_1"):want.add(i);break
EXTRA=["WATER_LILY","SPONGE","INK_SACK","PRISMARINE_SHARD","PRISMARINE_CRYSTALS","MAGMA_FISH","HARD_STONE","MITHRIL_ORE","SULPHUR","SLIME_BALL","ENDER_PEARL","BLAZE_ROD","GHAST_TEAR","STRING","SPIDER_EYE","BONE","ROTTEN_FLESH","SULPHUR_ORE","GLACITE","UMBER","TUNGSTEN","YOGGIE","SORROW","SLUDGE_JUICE","TARANTULA_WEB","CROPIE","SQUASH","FERMENTO","JACOBS_TICKET","RUSTY_COIN","TREASURITE","GLACITE_JEWEL","DIVAN_FRAGMENT","SHARK_FIN","GREAT_WHITE_SHARK_TOOTH","TARANTULA_SILK"]
want|=set(EXTRA)
def pct(c):
    m=re.match(r"([\d.]+)%",str(c or "100%"));return float(m.group(1))/100 if m else None
DROPS={}
for i,d in idx.items():
    for r in d.get("recipes",[]):
        if r.get("type")!="drops":continue
        extra=[clean(x).strip(" -") for x in r.get("extra",[]) if clean(x).strip() and "Requirements" not in clean(x)]
        for x in r.get("drops",[]):
            tid,_,amt=x["id"].partition(":")
            if tid not in want:continue
            a=amt.split("-")[-1] if amt else "1"
            try:a=int(float(a))
            except:a=1
            p=pct(x.get("chance"))
            DROPS.setdefault(tid,[]).append({"m":clean(r.get("name") or d["displayname"]),"a":a,"c":x.get("chance") or "","e":(a*p) if p is not None else 0,"req":" · ".join(extra[:3]),"lv":r.get("level")})
SRCDB={}
for k in sorted(want):
    ent={}
    L=sorted(DROPS.get(k,[]),key=lambda x:-x["e"])
    seen=set();top=[]
    for x in L:
        key=(x["m"],x["a"],x["c"])
        if key in seen:continue
        seen.add(key);top.append({kk:x[kk] for kk in("m","a","c","req","lv") if x[kk] not in (None,"")})
        if len(top)>=4:break
    if top:ent["d"]=top
    g=gens.get(nm(k).lower())
    if g:ent["min"]=1
    shops=[s for s in SRC.get(k,[]) if s[0]=="npc"][:2]
    if shops:ent["npc"]=[s[1]+": "+", ".join(f"{int(q) if q==int(q) else q}× {('монет' if c=='SKYBLOCK_COIN' else nm(c))}" for c,q in parse_cost(s[2])) for s in shops]
    r=recipe(k)
    if r and r[0]=="craft" and len(r[1])==1:
        b,q=list(r[1].items())[0];ent["from"]=[b,int(q)]
    if ent:ent["n"]=nm(k);SRCDB[k]=ent
print("const SRCDB="+json.dumps(SRCDB,ensure_ascii=False,separators=(",",":"))+";")
print("const NEU="+json.dumps(NODES,ensure_ascii=False)+";")
print("const NEU_TRACKS="+json.dumps(TR,ensure_ascii=False)+";")
print("const NEU_DATE="+json.dumps(sys.argv[2])+";")

# ---- meta setups (ids resolved to names here) ----
P4=lambda pre:[pre+"_HELMET",pre+"_CHESTPLATE",pre+"_LEGGINGS",pre+"_BOOTS"]
def piece(i,*pres):return [p[i] for p in map(P4,pres)]
META={
"cmb":[
 {"n":"Старт: до данжей","w":"Hub, Spider's Den, The End, F1–F2","tip":"Проще всего Golem. Ender Armor удваивает статы на острове The End (нужен Combat 12). Unstable Dragon — Combat 16, даёт крит и собирается из фрагментов.","s":[
  ["Оружие",["HYPER_CLEAVER","ASPECT_OF_THE_END","SUPER_CLEAVER","CLEAVER"]],
  ["Шлем",piece(0,"UNSTABLE_DRAGON","YOUNG_DRAGON","END","GOLEM_ARMOR")],["Нагрудник",piece(1,"UNSTABLE_DRAGON","YOUNG_DRAGON","END","GOLEM_ARMOR")],
  ["Поножи",piece(2,"UNSTABLE_DRAGON","YOUNG_DRAGON","END","GOLEM_ARMOR")],["Ботинки",piece(3,"UNSTABLE_DRAGON","YOUNG_DRAGON","END","GOLEM_ARMOR")]]},
 {"n":"Ранние данжи F3–F6 (Berserk)","w":"Catacombs F3–F6","tip":"Цель — 3/4 Shadow Assassin + Zombie Soldier Chestplate. Нагрудник Shadow Assassin по статам лучше, но это около 0,5% из Bedrock-сундука F5, и открыть его стоит 6 млн. Zombie Soldier падает с обычных мобов (2,5%) и надевается с Catacombs 9, поэтому его носят, пока не выпадет свой. Zombie Knight крепче, но нужен Catacombs 14.","s":[
  ["Оружие",["GIANT_CLEAVER","HYPER_CLEAVER"]],
  ["Шлем",["SHADOW_ASSASSIN_HELMET"]],["Нагрудник",["SHADOW_ASSASSIN_CHESTPLATE","ZOMBIE_KNIGHT_CHESTPLATE","ZOMBIE_SOLDIER_CHESTPLATE"]],
  ["Поножи",["SHADOW_ASSASSIN_LEGGINGS"]],["Ботинки",["SHADOW_ASSASSIN_BOOTS"]]]},
 {"n":"Поздно: F7","w":"Catacombs F6–F7","tip":"Giant's Sword — гринди F6 с RNG Meter на него. Necron и Hyperion — только F7.","s":[
  ["Оружие",["HYPERION","GIANTS_SWORD","GIANT_CLEAVER"]],["Шлем",["POWER_WITHER_HELMET"]],["Нагрудник",["POWER_WITHER_CHESTPLATE"]],["Поножи",["POWER_WITHER_LEGGINGS"]],["Ботинки",["POWER_WITHER_BOOTS"]]]}],
"mine":[
 {"n":"Старт: Dwarven Mines","w":"Royal Mines, коммишены, Mining Events","tip":"Glacite Armor носи до Crystal Hollows: Prospector лучше в самом начале, но быстро устаревает. Пет — Legendary Silverfish или Mithril Golem.","s":[
  ["Кирка",["REFINED_TITANIUM_PICKAXE","TITANIUM_PICKAXE","MITHRIL_PICKAXE","RUSTY_TITANIUM_PICKAXE"]],
  ["Шлем",piece(0,"GLACITE","MINER_OUTFIT")],["Нагрудник",piece(1,"GLACITE","MINER_OUTFIT")],["Поножи",piece(2,"GLACITE","MINER_OUTFIT")],["Ботинки",piece(3,"GLACITE","MINER_OUTFIT")]]},
 {"n":"Crystal Hollows","w":"Jungle, Magma Fields, Mithril Deposits","tip":"В Magma Fields нужна Heat Resistance — Flamebreaker, потом Armor of Yog (из 160 Yoggie).","s":[
  ["Дрель",["TITANIUM_DRILL_4","TITANIUM_DRILL_3","TITANIUM_DRILL_2","TITANIUM_DRILL_1","MITHRIL_DRILL_2","MITHRIL_DRILL_1","JUNGLE_PICKAXE"]],
  ["Шлем",piece(0,"ARMOR_OF_YOG","FLAME_BREAKER")],["Нагрудник",piece(1,"ARMOR_OF_YOG","FLAME_BREAKER")],["Поножи",piece(2,"ARMOR_OF_YOG","FLAME_BREAKER")],["Ботинки",piece(3,"ARMOR_OF_YOG","FLAME_BREAKER")]]},
 {"n":"Гемстоуны","w":"Crystal Hollows, Glacite Tunnels","tip":"Armor of Divan куётся из Divan Fragment (Mines of Divan) и Gemstone Mixture.","s":[
  ["Дрель",["DIVAN_DRILL","TITANIUM_DRILL_4"]],["Шлем",piece(0,"DIVAN")],["Нагрудник",piece(1,"DIVAN")],["Поножи",piece(2,"DIVAN")],["Ботинки",piece(3,"DIVAN")]]}],
"farm":[
 {"n":"Старт Garden","w":"Garden, Hub","tip":"Advanced Gardening Hoe/Axe за Copper — у них уже есть Replenish, это главный инструмент, пока нет книг.","s":[
  ["Инструмент",["THEORETICAL_HOE_WHEAT_3","THEORETICAL_HOE_WHEAT_2","THEORETICAL_HOE_WHEAT_1","ADVANCED_GARDENING_HOE"]],
  ["Шлем",piece(0,"PUMPKIN","FARM_ARMOR")],["Нагрудник",piece(1,"PUMPKIN","FARM_ARMOR")],["Поножи",piece(2,"PUMPKIN","FARM_ARMOR")],["Ботинки",piece(3,"PUMPKIN","FARM_ARMOR")]]},
 {"n":"Фарм-сет по гайду","w":"Garden","tip":"Порядок: 3/4 Tater (Melon) → Rancher's Boots (Farming 21) → 3/4 Cropie → 3/4 Squash → 3/4 Fermento → Fermento Boots. Helianthus — в последнюю очередь.","s":[
  ["Шлем",piece(0,"FERMENTO","SQUASH","CROPIE","MELON")],["Нагрудник",piece(1,"FERMENTO","SQUASH","CROPIE","MELON")],["Поножи",piece(2,"FERMENTO","SQUASH","CROPIE","MELON")],["Ботинки",["FERMENTO_BOOTS","RANCHERS_BOOTS"]]]}],
"fish":[
 {"n":"Старт","w":"Backwater Bayou","tip":"Challenging Rod = обычная удочка + 8 Rusty Coin у Junker Joel. Rusty Coin — мусор с рыбалки в Bayou.","s":[
  ["Удочка",["CHALLENGE_ROD"]],["Шлем",["ANGLER_HELMET"]],["Нагрудник",["ANGLER_CHESTPLATE"]],["Поножи",["ANGLER_LEGGINGS"]],["Ботинки",["ANGLER_BOOTS"]]]},
 {"n":"Средний","w":"Backwater Bayou","tip":"Lily Pad для удочек быстрее всего с Bayou Sludge (Fishing 15). Sponge — покупай у Builder.","s":[
  ["Удочка",["LEGEND_ROD","CHAMP_ROD"]],["Шлем",piece(0,"SPONGE")],["Нагрудник",piece(1,"SPONGE")],["Поножи",piece(2,"SPONGE")],["Ботинки",piece(3,"SPONGE")]]},
 {"n":"Поздний","w":"Fishing Festival, Crimson Isle","tip":"Shark Scale — из Sponge Armor и Shark Fin (Fishing Festival). Thunder и Magma Lord — лава-рыбалка на Crimson Isle.","s":[
  ["Удочка",["ROD_OF_THE_SEA"]],["Шлем",piece(0,"MAGMA_LORD","THUNDER","SHARK_SCALE")],["Нагрудник",piece(1,"MAGMA_LORD","THUNDER","SHARK_SCALE")],["Поножи",piece(2,"MAGMA_LORD","THUNDER","SHARK_SCALE")],["Ботинки",piece(3,"MAGMA_LORD","THUNDER","SHARK_SCALE")]]}]}
miss=[]
for b,L in META.items():
    for m in L:
        for sl in m["s"]:
            sl.append([nm(i) if i in idx else (miss.append(i) or i) for i in sl[1]])
if miss:sys.stderr.write("META missing: "+",".join(miss)+"\n")
print("const META="+json.dumps(META,ensure_ascii=False,separators=(",",":"))+";")

FORGE={i:int(rr["duration"]) for i,d in idx.items() for rr in d.get("recipes",[]) if rr.get("type")=="forge" and rr.get("duration")}
print("const FORGE="+json.dumps({k:[nm(k),v] for k,v in sorted(FORGE.items()) if ";" not in k},ensure_ascii=False,separators=(",",":"))+";")

# ---- minions ----
def _norm(cells):
    o={}
    for v in cells:
        if not v:continue
        a,_,q=v.rpartition(":") if re.search(r":\d+(\.\d+)?$",v) else (v,"","1")
        o[a]=o.get(a,0)+int(float(q or 1))
    return o
_npc={}
for i,d in idx.items():
    for rr in d.get("recipes",[]):
        if rr.get("type")=="npc_shop" and re.search(r"_GENERATOR_\d+",rr["result"]):
            _npc.setdefault(rr["result"].split(":")[0],(_norm(rr["cost"]),clean(d["displayname"]).replace(" (NPC)","")))
def _craft(i):
    d=idx.get(i)
    if not d:return None
    rr=d.get("recipe") or next((x for x in d.get("recipes") or [] if x and x.get("type")=="crafting"),None)
    if not rr or int(rr.get("count") or 1)!=1:return None
    return _norm([rr.get(a+b) for a in "ABC" for b in "123"])
def _raw(i,depth=0):
    r_=_craft(i) if (i.startswith("ENCHANTED_") or i.endswith("_BLOCK") or i=="CONCENTRATED_STONE") and depth<4 else None
    if r_ and len(r_)==1:
        b,q=next(iter(r_.items()));bb,m=_raw(b,depth+1);return bb,m*q
    return i,1
MIN={};RAW={}
fams=sorted({k.rsplit("_GENERATOR_",1)[0] for k in idx if re.search(r"_GENERATOR_\d+$",k)})
for f in fams:
    T_=[]
    for t in range(1,13):
        k=f"{f}_GENERATOR_{t}";d=idx.get(k)
        if not d:break
        npc="";c=_craft(k)
        if not c and k in _npc:c,npc=_npc[k]
        m=re.search(r"Actions: ([\d.]+)s"," ".join(clean(x) for x in d["lore"]))
        L=[[a,q] for a,q in (c or {}).items() if "_GENERATOR_" not in a and not re.match(r"^(WOOD|STONE|IRON|GOLD|DIAMOND)_(PICKAXE|AXE|HOE|SPADE|SWORD)$|^FISHING_ROD$|^SHEARS$|^BOW$",a)]
        for a,_q in L:
            b,mm=_raw(a)
            if mm>1:RAW[a]=[b,mm]
        T_.append([float(m.group(1)) if m else 0,L if c else 0]+([npc] if npc else []))
    MIN[f]=[clean(idx[f+"_GENERATOR_1"]["displayname"]).replace(" Minion I",""),(idx[f+"_GENERATOR_1"].get("crafttext") or "").replace("Requires: ",""),T_]
for k in list(SRCDB):
    b,mm=_raw(k)
    if mm>1:RAW[k]=[b,mm]
for b in {v[0] for v in RAW.values()}:
    for i in idx:
        if i.startswith("ENCHANTED_") and i not in RAW:
            pass
MN={a:nm(a) for f in MIN.values() for t in f[2] for a,_ in (t[1] or [])}
for v in RAW.values():MN[v[0]]=nm(v[0])
J=lambda o:re.sub(r"\b(LOG(?:_2)?|INK_SACK|RAW_FISH|SAND|DOUBLE_PLANT|RED_ROSE|STONE|HUGE_MUSHROOM_1)-(\d+)",r"\1:\2",json.dumps(o,ensure_ascii=False,separators=(",",":")))
print("const MIN="+J(MIN)+";");print("const RAWOF="+J(RAW)+";");print("const MNAME="+J(MN)+";")

# ---- pets ----
_pc=json.load(open(REPO+"/constants/pets.json"))
PETS={};PETRAW={}
def _pr(a):
    b,mm=_raw(a)
    if mm>1:PETRAW[a]=[b,mm]
    MN[a]=nm(a);MN[b]=nm(b)
for k in sorted({k.split(";")[0] for k,d in idx.items() if re.match(r".+;\d$",k) and "[Lvl" in clean(d["displayname"])}):
    rs=[i for i in range(6) if f"{k};{i}" in idx]
    if not rs or k=="GOLD_GOLEM":continue
    e=idx[f"{k};{rs[0]}"];kat={}
    for i in rs:
        for r_ in idx[f"{k};{i}"].get("recipes") or []:
            if r_ and r_.get("type")=="katgrade":
                it=[[x.rpartition(":")[0] if re.search(r":\d+$",x) else x,int(x.rpartition(":")[2]) if re.search(r":\d+$",x) else 1] for x in r_.get("items",[])]
                kat[i]=[r_["coins"],it,r_["time"]]
                for a,_ in it:_pr(a)
    c=_craft(f"{k};{rs[0]}");o=[rs]
    ent={"n":re.sub(r"^\[Lvl .*?\] ","",clean(e["displayname"])),"r":rs}
    if kat:ent["k"]=kat
    if c:
        ent["c"]=[[a,q] for a,q in c.items()]
        for a in c:_pr(a)
        ent["q"]=re.sub(r"^Requires:? ","",e.get("crafttext") or "")
    PETS[k]=ent
print("const PETS="+J(PETS)+";")
print("const PETRAW="+J(PETRAW)+";Object.assign(RAWOF,PETRAW);")
print("Object.assign(MNAME,"+J({k:v for k,v in MN.items()})+");")
print("const PXP="+J(_pc["pet_levels"])+";")

# ---- profile viewer ----
import base64
_ec=json.load(open(REPO+"/constants/essencecosts.json"));STARS={}
for k,v in _ec.items():
    L=[]
    for t in range(1,6):
        if str(t) not in v:break
        L.append([v[str(t)],[[x.rpartition(":")[0],int(x.rpartition(":")[2])] for x in (v.get("items") or {}).get(str(t),[])]])
    if L:STARS[k]=[v["type"],[x if x[1] else x[0] for x in L]]
print("const STARS="+J(STARS)+";")
PTEX={}
for k,p_ in PETS.items():
    for t in reversed(p_["r"]):
        m=re.search(r'Value:"([^"]+)"',idx[f"{k};{t}"].get("nbttag",""))
        u=m and re.search(rb"texture/([0-9a-f]+)",base64.b64decode(m.group(1)+"=="))
        if u:PTEX[k]=u.group(1).decode();break
print("const PTEX="+J(PTEX)+";")
