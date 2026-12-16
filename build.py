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
                    link="https://www.cheapshark.com/redirect?dealID=" + d["dealID"])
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
        except Exception as fehler:
            print("Keine Details:", g["titel"], fehler)
        time.sleep(1.6)


def karte(g):
    e = lambda k: html.escape(str(g.get(k) or ""))
    return f"""<article data-laden="{e('laden')}">
<img src="{e('bild')}" alt="" loading="lazy">
<div><h2>{e('titel')}</h2>
<p class="info">{e('laden')}<br>{e('genre')}</p>
<p>{e('text')}</p>
<a href="{e('link')}" target="_blank" rel="noopener">Zum Angebot</a></div>
<div class="preis"><strong>-{g['rabatt']:.0f}%</strong><span>{e('preis')}</span><s>{e('vorher')}</s></div>
</article>"""


SEITE = """<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lohnt sich heute</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#eef0f7,#171a2b);--flaeche:light-dark(#fff,#22263d);
--text:light-dark(#171a2b,#eef0f7);--akzent:light-dark(#4b32c3,#b3a4ff);--rabatt:#ffd23f}
body{margin:0 auto;max-width:860px;padding:24px 16px;background:var(--bg);color:var(--text);
font:16px/1.5 "Trebuchet MS",sans-serif}
h1{font-size:2.6rem;line-height:1.1;margin:0}h2{font-size:1.2rem;margin:0}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}
input,button{font:inherit;padding:8px 12px;border:2px solid var(--akzent);border-radius:6px;background:var(--flaeche);color:var(--text)}
button[aria-pressed=true]{background:var(--akzent);color:var(--bg)}
article{display:grid;grid-template-columns:120px 1fr auto;gap:16px;background:var(--flaeche);padding:16px;margin-bottom:10px;border-radius:8px}
article[hidden]{display:none}img{width:100%;border-radius:4px}a{color:var(--akzent);font-weight:bold}
.info{margin:4px 0;opacity:.75;font-size:.9rem}
.preis{display:flex;flex-direction:column;align-items:end}
.preis strong{background:var(--rabatt);color:#171a2b;font-size:1.6rem;padding:2px 10px;border-radius:4px}
@media(max-width:600px){article{grid-template-columns:1fr}img{max-width:240px}.preis{align-items:start}}
</style>
<h1>Lohnt sich heute</h1><p>Stand: STAND. Preise in US-Dollar.</p>
<nav><input id="suche" type="search" placeholder="Titel oder Genre" aria-label="Suchen">KNOEPFE</nav>
<main>KARTEN</main>
<script>
let laden="";
const filtern=()=>{const q=suche.value.toLowerCase();document.querySelectorAll("article").forEach(a=>
a.hidden=(laden&&a.dataset.laden!==laden)||!a.textContent.toLowerCase().includes(q))};
suche.oninput=filtern;
document.querySelectorAll("button").forEach(b=>b.onclick=()=>{laden=b.value;
document.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",x===b));filtern()});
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
             .replace("KARTEN", "\n".join(map(karte, spiele))))
    ziel = pathlib.Path("public")
    ziel.mkdir(exist_ok=True)
    (ziel / "index.html").write_text(seite, encoding="utf-8")
    print(len(spiele), "Spiele gespeichert")
