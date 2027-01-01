"""Opération unique : récupère les photos publiques de la Page pour la banque d'images. La clé n'est jamais affichée."""
import io, json, os, re, sys, tarfile, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
CLE = os.environ["FB_PAGE_TOKEN"].strip()
G = "https://graph.facebook.com/v27.0/"


def api(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": f"Bearer {CLE}"}), timeout=90) as r:
        return json.loads(r.read())


def pages(chemin, champs, limite, maxi=150, **plus):
    suite, n = None, 0
    while n < maxi:
        q = {"fields": champs, "limit": limite, **plus, **({"after": suite} if suite else {})}
        try:
            rep = api(G + chemin + "?" + urllib.parse.urlencode(q))
        except urllib.error.HTTPError as err:
            d = json.loads(err.read() or b"{}").get("error", {})
            print(chemin, "arrêt page", n, "code", d.get("code"), str(d.get("message"))[:150])
            if d.get("code") == 1 and limite > 10:
                limite //= 2
                continue
            return
        yield from rep["data"]
        n += 1
        suite = rep.get("paging", {}).get("cursors", {}).get("after")
        if not suite or not rep.get("paging", {}).get("next"):
            return


P, posts = {}, 0
sous = "media_type,media{image{src,width}},target{id}"
for p in pages("me/posts", f"id,message,created_time,permalink_url,is_published,parent_id,privacy{{value}},attachments{{{sous},subattachments.limit(60){{{sous}}}}}", 40):
    posts += 1
    if p.get("is_published") is False or p.get("privacy", {}).get("value") not in (None, "", "EVERYONE"):
        continue
    rang = 0
    for m in p.get("attachments", {}).get("data", []):
        for x in m.get("subattachments", {}).get("data", []) or [m]:
            i = x.get("target", {}).get("id")
            if x.get("media_type") != "photo" or not i or i in P:
                continue
            rang += 1
            P[i] = {"id": i, "post": p["id"], "rang": rang, "quand": p["created_time"], "texte": p.get("message", ""), "lien": p.get("permalink_url"), "partage": bool(p.get("parent_id")), "src": x.get("media", {}).get("image", {}).get("src")}
print(posts, "publications,", len(P), "photos")
avant = len(P)
for x in pages("me/photos", "id,created_time,name,link,album{name},images{source,width}", 50, type="uploaded"):
    im = x.get("images") or []
    grand = max(im, key=lambda k: k.get("width", 0))["source"] if im else None
    if x["id"] in P:
        P[x["id"]]["src"] = grand or P[x["id"]]["src"]
        P[x["id"]]["album"] = x.get("album", {}).get("name")
    elif grand:
        P[x["id"]] = {"id": x["id"], "post": "", "rang": 1, "quand": x["created_time"], "texte": x.get("name", ""), "lien": x.get("link"), "album": x.get("album", {}).get("name"), "partage": False, "src": grand}
print(len(P) - avant, "photos en plus dans les albums")
from collections import Counter
print(sorted(Counter(x["quand"][:4] for x in P.values()).items()))


def prendre(x):
    try:
        with urllib.request.urlopen(x["src"], timeout=60) as r:
            return x["id"], r.read()
    except Exception as err:
        return x["id"], None


poids = rate = 0
with tarfile.open("banque.tar", "w") as t, ThreadPoolExecutor(12) as ex:
    for i, b in ex.map(prendre, [x for x in P.values() if x.get("src")]):
        if not b:
            rate += 1
            continue
        poids += len(b)
        inf = tarfile.TarInfo(f"{i}.jpg"); inf.size = len(b); t.addfile(inf, io.BytesIO(b))
    fiches = json.dumps([{k: v for k, v in x.items() if k != "src"} for x in P.values()], ensure_ascii=False).encode()
    inf = tarfile.TarInfo("fiches.json"); inf.size = len(fiches); t.addfile(inf, io.BytesIO(fiches))
print(poids // 10**6, "Mo,", rate, "échec(s)")
