"""Holt PC-Angebote und baut daraus die Webseite public/index.html."""
import datetime, html, json, pathlib, time, urllib.request

# Deine Geheimtipps: Spiele, die trotz mässiger Bewertung immer erscheinen sollen
GEHEIMTIPPS = []  # z.B. ["Titel 1", "Titel 2"]
LAEDEN = ["steam", "epic", "origin", "ea", "uplay", "ubisoft", "microsoft"]
API = "https://www.cheapshark.com/api/1.0/"


def lade(url):
    req = urllib.request.Request(url, headers={"User-Agent": "GameDeals/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def ist_gut(d):
    steam, anzahl = int(d["steamRatingPercent"]), int(d["steamRatingCount"])
    tipp = any(t.lower() in d["title"].lower() for t in GEHEIMTIPPS)
    return tipp or int(d["metacriticScore"]) >= 75 or (steam >= 75 and anzahl >= 200)


def angebote():
    funde = {}
    for s in lade(API + "stores"):
        name = s["storeName"].lower()
        if not s["isActive"] or name.split()[0] not in LAEDEN:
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
                preis = "Gratis" if float(d["salePrice"]) == 0 else f"{d['salePrice']} $"
                funde[d["title"]] = dict(
                    titel=d["title"], laden=s["storeName"], rabatt=rabatt, preis=preis,
                    vorher=f"{d['normalPrice']} $", bild=d["thumb"], appid=d["steamAppID"],
                    link="https://www.cheapshark.com/redirect?dealID=" + d["dealID"],
                    steam=int(d["steamRatingPercent"]), meta=int(d["metacriticScore"]))
            if len(deals) < 60:
                break
            time.sleep(1)
    return sorted(funde.values(), key=lambda x: -x["rabatt"])


def epic_gratis():
    url = ("https://store-site-backend-static.ak.epicgames.com/"
           "freeGamesPromotions?locale=de&country=CH")
    funde = []
    for e in lade(url)["data"]["Catalog"]["searchStore"]["elements"]:
        angebot = (e.get("promotions") or {}).get("promotionalOffers") or []
        if not any(o["discountSetting"]["discountPercentage"] == 0
                   for a in angebot for o in a["promotionalOffers"]):
            continue
        seiten = (e.get("catalogNs") or {}).get("mappings") or []
        slug = seiten[0]["pageSlug"] if seiten else e.get("productSlug")
        bilder = e.get("keyImages") or [{}]
        funde.append(dict(
            titel=e["title"], laden="Epic Games Store", rabatt=100, preis="Gratis",
            vorher="", bild=bilder[0].get("url", ""), appid=None, text=e.get("description", ""),
            link=f"https://store.epicgames.com/de/p/{slug}" if slug else "https://store.epicgames.com/de/free-games"))
    return funde


def details(spiele):
    """Genre und Beschreibung von Steam (nur die ersten 150, sonst bremst Steam)."""
    for g in [s for s in spiele if s["appid"]][:150]:
        try:
            a = lade(f"https://store.steampowered.com/api/appdetails?appids={g['appid']}&l=german&cc=ch")
            d = a[g["appid"]]["data"]
            g["genre"] = ", ".join(x["description"] for x in d.get("genres", []))
            g["text"] = html.unescape(d.get("short_description", ""))
            if d.get("price_overview"):
                g["chf"] = d["price_overview"]["final_formatted"]
        except Exception as fehler:
            print("Keine Details:", g["titel"], fehler)
        time.sleep(1.6)


def bild(g):
    """Grosses Steam-Bild, sonst das kleine aus der Datenquelle."""
    if g.get("appid"):
        return f"https://cdn.akamai.steamstatic.com/steam/apps/{g['appid']}/header.jpg"
    return html.escape(g.get("bild") or "")


def karte(g):
    e = lambda k: html.escape(str(g.get(k) or ""))
    bew = g.get("steam") or 0
    plakette = f'<span class="bew">👍 {bew}%</span>' if bew else ""
    preis = html.escape(g.get("chf") or g["preis"])
    vorher = "" if g.get("chf") else e("vorher")
    genres = e("genre")
    return f"""<article data-laden="{e('laden')}" data-genre="{genres}" data-rabatt="{g['rabatt']:.0f}" data-bew="{bew}" data-titel="{e('titel')}">
{plakette}<img src="{bild(g)}" alt="" loading="lazy" onerror="this.onerror=null;this.src='{e('bild')}'">
<div><h2>{e('titel')}</h2>
<p class="info">{e('laden')}<br>{genres}</p>
<p>{e('text')}</p>
<a href="{e('link')}" target="_blank" rel="noopener">Zum Angebot</a></div>
<div class="preis"><strong>-{g['rabatt']:.0f}%</strong><span>{preis}</span><s>{vorher}</s></div>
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
nav{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}
input,button,select{font:inherit;padding:8px 14px;border:2px solid var(--akzent);border-radius:99px;background:var(--flaeche);color:var(--text)}
button[aria-pressed=true]{background:var(--akzent);color:var(--bg)}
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
.bew{position:absolute;top:8px;right:8px;background:#15132bd0;color:#fff;padding:2px 10px;border-radius:99px;font-size:.85rem}
</style>
<link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Nunito:wght@400;700&display=swap" rel="stylesheet">
<h1><i></i>LootDrop</h1><p>Stand: STAND. Preise in US-Dollar.</p>
<nav><input id="suche" type="search" placeholder="Titel oder Genre" aria-label="Suchen">KNOEPFE</nav>
<nav><select id="sortierung" aria-label="Sortieren"><option value="rabatt">Höchster Rabatt</option><option value="bew">Beste Bewertung</option><option value="titel">A–Z</option></select>
<select id="genre" aria-label="Genre"><option value="">Alle Genres</option>GENRES</select>
<select id="mindest" aria-label="Mindestrabatt"><option value="0">Ab 50 %</option><option value="70">Ab 70 %</option><option value="90">Ab 90 %</option><option value="100">Nur gratis</option></select>
<span id="anz"></span></nav>
<main>KARTEN</main>
<script>
let laden="";
const karten=[...document.querySelectorAll("article")],liste=document.querySelector("main");
const filtern=()=>{const q=suche.value.toLowerCase(),g=genre.value,m=+mindest.value;let n=0;
karten.forEach(a=>{const ok=(!laden||a.dataset.laden===laden)&&(!g||a.dataset.genre.split(", ").includes(g))
&&+a.dataset.rabatt>=m&&a.textContent.toLowerCase().includes(q);a.hidden=!ok;n+=ok});anz.textContent=n+" Spiele"};
const sortieren=()=>{const s=sortierung.value;karten.sort((a,b)=>s==="titel"?a.dataset.titel.localeCompare(b.dataset.titel)
:+b.dataset[s]-+a.dataset[s]).forEach(a=>liste.append(a))};
suche.oninput=genre.onchange=mindest.onchange=filtern;sortierung.onchange=sortieren;
document.querySelectorAll("button").forEach(b=>b.onclick=()=>{laden=b.value;
document.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",x===b));filtern()});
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
    details(spiele)
    knoepfe = '<button value="" aria-pressed="true">Alle</button>' + "".join(
        f'<button value="{html.escape(n)}" aria-pressed="false">{html.escape(n)}</button>'
        for n in sorted({s["laden"] for s in spiele}))
    stand = datetime.datetime.now(datetime.timezone.utc).strftime("%d.%m.%Y, %H:%M UTC")
    seite = (SEITE.replace("STAND", stand).replace("KNOEPFE", knoepfe)
             .replace("GENRES", "".join(f"<option>{html.escape(x)}</option>" for x in sorted({x for s in spiele for x in (s.get("genre") or "").split(", ") if x})))
             .replace("KARTEN", "\n".join(map(karte, spiele))))
    ziel = pathlib.Path("public")
    ziel.mkdir(exist_ok=True)
    (ziel / "index.html").write_text(seite, encoding="utf-8")
    print(len(spiele), "Spiele gespeichert")
