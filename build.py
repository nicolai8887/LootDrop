"""LootDrop: holt PC-Angebote und Gratis-Demos und baut public/index.html."""
import datetime, html, json, os, pathlib, re, time, urllib.request

GEHEIMTIPPS = []  # Spiele, die trotz mässiger Bewertung immer erscheinen sollen
LAEDEN = ["steam", "epic", "origin", "ea", "uplay", "ubisoft", "microsoft"]
API = "https://www.cheapshark.com/api/1.0/"
STEAM = "https://store.steampowered.com/"
KEIN_SPIEL = re.compile(r"\b(soundtrack|dlc|season pass|bundle|artbook|upgrade|expansion pass)\b", re.I)


def lade(url):
    req = urllib.request.Request(url, headers={"User-Agent": "LootDrop/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def punkte(d):
    """Gewichtete Qualität: wenige Bewertungen zählen weniger (Richtung 70 %)."""
    s, n, m = int(d["steamRatingPercent"]), int(d["steamRatingCount"]), int(d["metacriticScore"])
    return max((s * n + 70 * 100) / (n + 100) if n else 0, m)


def ist_gut(d):
    if KEIN_SPIEL.search(d["title"]):
        return False
    if any(t.lower() in d["title"].lower() for t in GEHEIMTIPPS):
        return True
    return punkte(d) >= 75 and (int(d["steamRatingCount"]) >= 100 or int(d["metacriticScore"]) >= 75)


def angebote():
    funde = {}
    for s in lade(API + "stores"):
        if not s["isActive"] or s["storeName"].lower().split()[0] not in LAEDEN:
            continue
        for seite in range(5):
            deals = lade(f"{API}deals?storeID={s['storeID']}&pageSize=60&pageNumber={seite}&sortBy=Savings")
            for d in deals:
                rabatt = float(d["savings"])
                if rabatt <= 50 or not ist_gut(d):
                    continue
                alt = funde.get(d["title"])
                if alt and alt["rabatt"] >= rabatt:
                    continue
                funde[d["title"]] = dict(
                    art="angebot", titel=d["title"], laden=s["storeName"], rabatt=rabatt,
                    preis="Gratis" if float(d["salePrice"]) == 0 else f"{d['salePrice']} $",
                    preisnum=float(d["salePrice"]), vorher=f"{d['normalPrice']} $", bild=d["thumb"],
                    appid=d["steamAppID"], gameid=d["gameID"], steam=int(d["steamRatingPercent"]),
                    link="https://www.cheapshark.com/redirect?dealID=" + d["dealID"])
            if len(deals) < 60:
                break
            time.sleep(1)
    return sorted(funde.values(), key=lambda x: -x["rabatt"])


def epic_gratis():
    url = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=de&country=CH"
    funde = []
    for e in lade(url)["data"]["Catalog"]["searchStore"]["elements"]:
        bis = None
        for a in (e.get("promotions") or {}).get("promotionalOffers") or []:
            for o in a["promotionalOffers"]:
                if o["discountSetting"]["discountPercentage"] == 0:
                    bis = o["endDate"][:10]
        if not bis:
            continue
        seiten = (e.get("catalogNs") or {}).get("mappings") or []
        slug = seiten[0]["pageSlug"] if seiten else e.get("productSlug")
        bilder = e.get("keyImages") or [{}]
        funde.append(dict(
            art="angebot", titel=e["title"], laden="Epic Games Store", rabatt=100, preis="Gratis",
            vorher="", bild=bilder[0].get("url", ""), appid=None, text=e.get("description", ""),
            bis=f"{bis[8:]}.{bis[5:7]}.",
            link=f"https://store.epicgames.com/de/p/{slug}" if slug else "https://store.epicgames.com/de/free-games"))
    return funde


def tiefstpreise(spiele):
    """Markiert Spiele, die gerade so billig sind wie noch nie (laut CheapShark)."""
    mit = [s for s in spiele if s.get("gameid")]
    for i in range(0, len(mit), 25):
        gruppe = mit[i:i + 25]
        try:
            daten = lade(API + "games?ids=" + ",".join(g["gameid"] for g in gruppe))
            for g in gruppe:
                tief = float(daten[g["gameid"]]["cheapestPriceEver"]["price"])
                g["tief"] = g["preisnum"] <= tief + 0.005
        except Exception as fehler:
            print("Tiefstpreis fehlt:", fehler)
        time.sleep(1)


def details(spiele):
    """Genre, Beschreibung und Franken-Preis von Steam (max. 150, sonst bremst Steam)."""
    for g in [s for s in spiele if s.get("appid")][:150]:
        try:
            d = lade(f"{STEAM}api/appdetails?appids={g['appid']}&l=german&cc=ch")[g["appid"]]["data"]
            g["genre"] = ", ".join(x["description"] for x in d.get("genres", []))
            g["text"] = html.unescape(d.get("short_description", ""))
            if d.get("price_overview"):
                g["chf"] = d["price_overview"]["final_formatted"]
        except Exception as fehler:
            print("Keine Details:", g["titel"], fehler)
        time.sleep(1.6)


def demos():
    """Neueste Steam-Demos. Fehlt die Bewertung (neues Spiel), bleibt die Demo drin."""
    url = f"{STEAM}search/results/?query&start=0&count=50&category1=10&sort_by=Released_DESC&infinite=1&json=1&cc=ch&l=german"
    zeilen = re.findall(r'data-ds-appid="(\d+)"', lade(url).get("results_html", ""))
    funde = []
    for appid in list(dict.fromkeys(zeilen))[:24]:
        try:
            d = lade(f"{STEAM}api/appdetails?appids={appid}&l=german&cc=ch")[appid]["data"]
            voll = (d.get("fullgame") or {}).get("appid")
            prozent = 0
            if voll:
                z = lade(f"{STEAM}appreviews/{voll}?json=1&num_per_page=0&purchase_type=all&language=all")["query_summary"]
                if z["total_reviews"] >= 20:
                    prozent = round(100 * z["total_positive"] / z["total_reviews"])
            if 0 < prozent < 70:
                continue
            funde.append(dict(
                art="demo", titel=(d.get("fullgame") or {}).get("name") or d["name"], laden="Steam Demo",
                rabatt=0, preis="Gratis-Demo", vorher="", bild="", appid=appid, steam=prozent,
                genre=", ".join(x["description"] for x in d.get("genres", [])),
                text=html.unescape(d.get("short_description", "")), link=f"{STEAM}app/{appid}"))
        except Exception as fehler:
            print("Demo übersprungen:", appid, fehler)
        time.sleep(1.6)
    return funde


def verlauf(spiele, ziel):
    """Merkt sich, seit wann ein Spiel im Angebot ist (Datei data.json der letzten Seite)."""
    alt = {}
    try:
        besitzer, repo = os.environ["GITHUB_REPOSITORY"].split("/")
        alt = lade(f"https://{besitzer}.github.io/{repo}/data.json")
    except Exception:
        pass
    heute = datetime.date.today()
    neu = {}
    for g in spiele:
        erst = alt.get(g["titel"], heute.isoformat())
        g["neu"] = bool(alt) and g["titel"] not in alt
        g["tage"] = (heute - datetime.date.fromisoformat(erst)).days
        neu[g["titel"]] = erst
    (ziel / "data.json").write_text(json.dumps(neu), encoding="utf-8")


def bild(g):
    if g.get("appid"):
        return f"https://cdn.akamai.steamstatic.com/steam/apps/{g['appid']}/header.jpg"
    return html.escape(g.get("bild") or "")


def karte(g):
    e = lambda k: html.escape(str(g.get(k) or ""))
    bew = g.get("steam") or 0
    marken = ""
    if g.get("tief"):
        marken += '<span class="marke tief">🔥 Tiefstpreis</span>'
    if g.get("neu"):
        marken += '<span class="marke neu">NEU</span>'
    if g.get("bis"):
        marken += f'<span class="marke">bis {e("bis")}</span>'
    elif g["art"] == "angebot" and g.get("tage", 0) > 0:
        marken += f'<span class="marke">seit {g["tage"]} Tagen</span>'
    if bew:
        marken += f'<span class="marke">👍 {bew}%</span>'
    preis = html.escape(g.get("chf") or g["preis"])
    schild = f"-{g['rabatt']:.0f}%" if g["art"] == "angebot" else "DEMO"
    vorher = "" if g.get("chf") else e("vorher")
    zurueck = "Zur Demo" if g["art"] == "demo" else "Zum Angebot"
    return f"""<article data-art="{g['art']}" data-laden="{e('laden')}" data-genre="{e('genre')}" data-rabatt="{g['rabatt']:.0f}" data-bew="{bew}" data-tief="{int(bool(g.get('tief')))}" data-neu="{int(bool(g.get('neu')))}" data-tage="{g.get('tage', 0)}" data-titel="{e('titel')}">
<button class="herz" aria-label="Merken">♡</button>
<img src="{bild(g)}" alt="" loading="lazy" onerror="this.onerror=null;this.src='{e('bild')}'">
<div><div class="marken">{marken}</div><h2>{e('titel')}</h2>
<p class="info">{e('laden')}<br>{e('genre')}</p>
<p>{e('text')}</p>
<a href="{e('link')}" target="_blank" rel="noopener">{zurueck}</a></div>
<div class="preis"><strong>{schild}</strong><span>{preis}</span><s>{vorher}</s></div>
</article>"""


SEITE = """<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LootDrop</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#edeef8,#15132b);--flaeche:light-dark(#fff,#211e40);
--text:light-dark(#15132b,#f1f0fb);--akzent:light-dark(#5232d6,#a995ff);--gold:#ffc928}
body{margin:0 auto;max-width:1100px;padding:24px 16px;background:var(--bg);color:var(--text);
font:16px/1.5 "Nunito","Trebuchet MS",sans-serif}
h1{display:flex;align-items:center;gap:14px;font:3rem/1 "Lilita One",Impact,sans-serif;margin:0}
h1 i{width:40px;height:34px;border-radius:6px;transform:rotate(-10deg);
background:linear-gradient(#15132b 0 0) center/100% 5px no-repeat var(--gold)}
h2{font-size:1.15rem;line-height:1.3;margin:0}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}
input,button,select{font:inherit;padding:8px 14px;border:2px solid var(--akzent);border-radius:99px;background:var(--flaeche);color:var(--text)}
nav button[aria-pressed=true]{background:var(--akzent);color:var(--bg)}
#ansicht_ button{font-weight:bold;padding:10px 20px}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
article{position:relative;display:flex;flex-direction:column;background:var(--flaeche);border-radius:14px;overflow:hidden}
article[hidden]{display:none}
img{width:100%;aspect-ratio:460/215;object-fit:cover}
article>div:not(.preis){padding:12px 14px;flex:1}
a{color:var(--akzent);font-weight:bold}.info{margin:4px 0;opacity:.75;font-size:.9rem}
article p:not(.info){display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.preis{display:flex;gap:10px;align-items:center;padding:0 14px 14px}
.preis strong{background:var(--gold);color:#15132b;font-size:1.4rem;padding:2px 10px;border-radius:8px}
.preis s{opacity:.6}
.marken{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
.marke{font-size:.8rem;padding:1px 9px;border-radius:99px;background:light-dark(#e3e0fa,#322e5c)}
.marke.tief{background:#e8402a;color:#fff}.marke.neu{background:var(--gold);color:#15132b;font-weight:bold}
.herz{position:absolute;top:8px;right:8px;width:40px;height:40px;padding:0;border:0;border-radius:50%;
background:#15132bcc;color:#ff6b8a;font-size:1.4rem;line-height:1;cursor:pointer}
.leer{grid-column:1/-1;text-align:center;opacity:.7}
</style>
<link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Nunito:wght@400;700&display=swap" rel="stylesheet">
<h1><i></i>LootDrop</h1><p>Stand: STAND. Preise in US-Dollar, bei Steam-Spielen in Franken.</p>
<nav id="ansicht_"><button data-v="angebote" aria-pressed="true">Angebote</button><button data-v="demo" aria-pressed="false">Gratis-Demos</button><button data-v="merk" aria-pressed="false">♥ Merkliste</button></nav>
<nav id="laeden"><input id="suche" type="search" placeholder="Titel oder Genre" aria-label="Suchen">KNOEPFE</nav>
<nav><select id="sortierung" aria-label="Sortieren"><option value="rabatt">Höchster Rabatt</option><option value="bew">Beste Bewertung</option><option value="tage">Neueste zuerst</option><option value="titel">A–Z</option></select>
<select id="genre" aria-label="Genre"><option value="">Alle Genres</option>GENRES</select>
<select id="mindest" aria-label="Mindestrabatt"><option value="0">Ab 50 %</option><option value="70">Ab 70 %</option><option value="90">Ab 90 %</option><option value="100">Nur gratis</option></select>
<select id="extra" aria-label="Besonderes"><option value="">Alle</option><option value="tief">🔥 Nur Tiefstpreis</option><option value="neu">Nur neu</option></select>
<span id="anz"></span></nav>
<main>KARTEN<p class="leer" id="leer" hidden>Nichts gefunden. Probier andere Filter.</p></main>
<script>
let laden="",ansicht="angebote",merk=[];
try{merk=JSON.parse(localStorage.getItem("lootdrop-merk"))||[]}catch(e){}
const karten=[...document.querySelectorAll("article")],liste=document.querySelector("main");
const filtern=()=>{const q=suche.value.toLowerCase(),g=genre.value,m=+mindest.value,x=extra.value;let n=0;
karten.forEach(a=>{const d=a.dataset,h=merk.includes(d.titel),b=a.querySelector(".herz");
b.textContent=h?"♥":"♡";b.setAttribute("aria-pressed",h);
const ok=(ansicht==="merk"?h:d.art===(ansicht==="demo"?"demo":"angebot"))&&(!laden||d.laden===laden)
&&(!g||d.genre.split(", ").includes(g))&&(d.art==="demo"||+d.rabatt>=m)&&(!x||d[x]==="1")&&a.textContent.toLowerCase().includes(q);
a.hidden=!ok;n+=ok});anz.textContent=n+(n===1?" Spiel":" Spiele");leer.hidden=n>0};
const sortieren=()=>{const s=sortierung.value;karten.sort((a,b)=>s==="titel"?a.dataset.titel.localeCompare(b.dataset.titel)
:s==="tage"?a.dataset.tage-b.dataset.tage:+b.dataset[s]-+a.dataset[s]).forEach(a=>liste.insertBefore(a,leer))};
const wahl=(box,f)=>box.querySelectorAll("button").forEach(b=>b.onclick=()=>{f(b);
box.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",x===b));filtern()});
wahl(laeden,b=>laden=b.value);
wahl(ansicht_,b=>{ansicht=b.dataset.v;laden="";laeden.querySelectorAll("button").forEach((x,i)=>x.setAttribute("aria-pressed",i===0))});
liste.onclick=e=>{const b=e.target.closest(".herz");if(!b)return;const t=b.closest("article").dataset.titel;
merk=merk.includes(t)?merk.filter(x=>x!==t):[...merk,t];try{localStorage.setItem("lootdrop-merk",JSON.stringify(merk))}catch(e){}filtern()};
suche.oninput=genre.onchange=mindest.onchange=extra.onchange=filtern;sortierung.onchange=sortieren;
sortieren();filtern();
</script></html>"""

if __name__ == "__main__":
    spiele = angebote()
    try:
        gratis = epic_gratis()
        namen = {g["titel"] for g in gratis}
        spiele = gratis + [s for s in spiele if s["titel"] not in namen]
    except Exception as fehler:
        print("Epic nicht erreichbar:", fehler)
    if not spiele:
        raise SystemExit("Keine Angebote gefunden, alte Seite bleibt online.")
    tiefstpreise(spiele)
    details(spiele)
    try:
        demoliste = demos()
    except Exception as fehler:
        print("Demos nicht erreichbar:", fehler)
        demoliste = []
    alle = spiele + demoliste
    ziel = pathlib.Path("public")
    ziel.mkdir(exist_ok=True)
    verlauf(alle, ziel)
    knoepfe = '<button value="" aria-pressed="true">Alle Läden</button>' + "".join(
        f'<button value="{html.escape(n)}" aria-pressed="false">{html.escape(n)}</button>'
        for n in sorted({s["laden"] for s in spiele}))
    genres = sorted({x for s in alle for x in (s.get("genre") or "").split(", ") if x})
    stand = datetime.datetime.now(datetime.timezone.utc).strftime("%d.%m.%Y, %H:%M UTC")
    seite = (SEITE.replace("STAND", stand).replace("KNOEPFE", knoepfe)
             .replace("GENRES", "".join(f"<option>{html.escape(x)}</option>" for x in genres))
             .replace("KARTEN", "\n".join(map(karte, alle))))
    (ziel / "index.html").write_text(seite, encoding="utf-8")
    print(len(spiele), "Angebote,", len(demoliste), "Demos gespeichert")
