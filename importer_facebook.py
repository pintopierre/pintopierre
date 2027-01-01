"""Ajoute à data/articles.json les nouvelles publications de la Page Facebook.

La clé est lue dans la variable FB_PAGE_TOKEN (secret GitHub). Ne jamais l'écrire dans un fichier.
"""
import io, json, os, re, sys, unicodedata, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from deplacements import reperer

R = Path(__file__).parent
API = "https://graph.facebook.com/v27.0/me/posts"
CHAMPS = "id,message,created_time,full_picture,permalink_url,status_type,parent_id"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
COMMUNES = r"zillisheim|brunstatt|didenheim|rixheim|riedisheim|habsheim|eschentzwiller|zimmersheim|bruebach|flaxlanden|heimsbrunn|galfingue|morschwiller"


def appeler(url, cle=None):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {cle}"} if cle else {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def theme(titre, texte):
    """Un seul thème par article. Les mots-dièse de fin de publication ne comptent pas."""
    t = re.sub(r"(?:\s*#\w+)+\s*$", "", texte).lower()
    ti = titre.lower()

    def y(motif, ou=t):
        return re.search(motif, ou)
    if y(r"m2a|conseil d.agglom", ti) or y(r"conseil d.agglom") and not y("conseil municipal"):
        return "m2A"
    if y(r"santé|hôpital|cancer|ambulanc|centres? de soins|protoxyde|octobre rose", ti) or y(r"cancer|protoxyde|ambulancier|centres? de soins"):
        return "Santé"
    if y(r"violence|policier|police|agression|cambriolage|chaos|délinquance|incendi", ti) and not y(r"assemblée nationale|marinelepen"):
        return "Sécurité"
    if y(COMMUNES) or y(r"5\s?(?:e|ᵉ|ème)\s+circonscription|notre circonscription") or y("becht", ti) and not y("présidentielle|candidat"):
        return "5e circonscription"
    if y("mulhous") and not (y("marinelepen|adhesions") and not y("mulhous", ti)):
        return "Mulhouse"
    if y(r"alsac|colmar|haguenau|eguisheim|haut-rhin|strasbourg|wittelsheim|masevaux|grand est"):
        return "Alsace"
    if y("conseil municipal"):
        return "Mulhouse"
    return "National"


def titre(message):
    ligne = next(l for l in message.splitlines() if re.search(r"\w", l))
    ligne = re.sub(r"^[^\w«\"#]+", "", ligne).replace("#", "").strip()
    ligne = "".join(c for c in ligne if unicodedata.category(c) not in ("So", "Cs", "Cf", "Sk") and c != "\ufe0f").strip()
    if len(ligne) > 95:
        phrase = re.match(r".{20,95}?[.!?](?=\s)", ligne)
        ligne = phrase.group(0) if phrase else ligne[:90].rsplit(" ", 1)[0] + "…"
    return re.sub(r"\s+", " ", ligne).rstrip(" .:") or "Publication"


def adresse(t, jour):
    t = unicodedata.normalize("NFKD", t.replace("’", " ").replace("'", " ")).encode("ascii", "ignore").decode().lower()
    return jour + "-" + "-".join(re.findall(r"[a-z0-9]+", t)[:8])


def cadrage(im):
    """Point à garder au centre de la vignette : le milieu des visages s'il y en a, sinon le tiers haut."""
    try:
        import cv2
        import numpy as np
        g = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY)
        m = min(im.size) // 14
        v = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml").detectMultiScale(g, 1.1, 7, minSize=(m, m))
        if len(v):
            return [round(float(np.mean([x + w / 2 for x, y, w, h in v])) / im.width, 3), round(float(np.mean([y + h / 2 for x, y, w, h in v])) / im.height, 3)]
    except (ImportError, AttributeError) as err:
        print("Cadrage simple :", type(err).__name__)
    return [0.5, 0.36 if im.height > im.width else 0.5]


def photo(post, nom):
    # Seules les photos et vidéos publiées par la Page sont reprises, pas les images de liens externes.
    if not post.get("full_picture") or post.get("status_type") not in ("added_photos", "added_video"):
        return None, None
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(appeler(post["full_picture"]))).convert("RGB")
    except (OSError, ValueError) as err:
        print("Photo ignorée :", type(err).__name__)
        return None, None
    im.thumbnail((1400, 1400))
    foyer = cadrage(im)
    im.save(R / "data/photos" / f"{nom}.jpg", quality=85)
    return f"{nom}.jpg", foyer


def convertir(post, pris):
    d = datetime.strptime(post["created_time"], "%Y-%m-%dT%H:%M:%S%z").astimezone(ZoneInfo("Europe/Paris"))
    texte = post["message"].strip()
    t = titre(texte)
    base = nom = adresse(t, d.strftime("%Y-%m-%d"))
    n = 2
    while nom in pris:
        nom, n = f"{base}-{n}", n + 1
    pris.add(nom)
    fichier, foyer = photo(post, nom)
    return {"id": nom, "titre": t, "tri": d.strftime("%Y-%m-%dT%H:%M"),
            "date": f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}",
            "theme": theme(t, texte), "lien": post.get("permalink_url"), "photo": fichier, "foyer": foyer, "etape": reperer(texte, t, d.strftime("%Y-%m-%d")),
            "texte": [p.strip() for p in re.split(r"\n\s*\n", texte) if p.strip()],
            "source": "facebook", "fb": post["id"]}


def completer_videos(arts, cle):
    """Repère la vidéo des publications qui mélangent photos et vidéos (les autres ont un lien /reel/)."""
    reste = {a["fb"]: a for a in arts if a.get("fb") and "video" not in a}
    url = API + "?" + urllib.parse.urlencode({"fields": "id,attachments{media_type,target{id},subattachments{media_type,target{id}}}", "limit": 50})
    try:
        for _ in range(12):
            if not reste:
                break
            rep = json.loads(appeler(url, cle))
            for p in rep["data"]:
                a = reste.pop(p["id"], None)
                if a is None:
                    continue
                pieces = [x for m in p.get("attachments", {}).get("data", []) for x in [m] + m.get("subattachments", {}).get("data", [])]
                a["video"] = next((x["target"]["id"] for x in pieces if str(x.get("media_type", "")).startswith("video") and x.get("target", {}).get("id")), "")
            suite = rep.get("paging", {}).get("cursors", {}).get("after")
            if not suite or not rep.get("paging", {}).get("next"):
                break
            url = re.sub(r"&after=.*", "", url) + "&after=" + urllib.parse.quote(suite)
        print(sum(1 for a in arts if a.get("video")), "publication(s) avec vidéo")
    except (urllib.error.HTTPError, KeyError, ValueError) as err:
        print("Vidéos non complétées :", type(err).__name__, getattr(err, "code", ""))


def main():
    cle = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not cle:
        print("Aucune clé Facebook : import ignoré.")
        return
    conf = json.loads((R / "config.json").read_text("utf-8"))
    chemin = R / "data/articles.json"
    arts = json.loads(chemin.read_text("utf-8"))
    connus, pris = {a.get("fb") for a in arts}, {a["id"] for a in arts}
    url = API + "?" + urllib.parse.urlencode({"fields": CHAMPS, "limit": 50, "since": conf["importer_depuis"]})
    try:
        posts = []
        for _ in range(20):
            rep = json.loads(appeler(url, cle))
            posts += rep["data"]
            suite = rep.get("paging", {}).get("cursors", {}).get("after")
            if not suite or not rep.get("paging", {}).get("next") or any(p["id"] in connus for p in rep["data"]) and not conf.get("tout_relire"):
                break
            url = API + "?" + urllib.parse.urlencode({"fields": CHAMPS, "limit": 50, "since": conf["importer_depuis"], "after": suite})
    except urllib.error.HTTPError as err:
        try:
            detail = json.loads(err.read())["error"]
            sys.exit(f"Facebook refuse la demande (code {detail.get('code')}) : {detail.get('message')}")
        except (ValueError, KeyError):
            sys.exit(f"Facebook refuse la demande (HTTP {err.code}).")
    nouveaux = []
    for p in posts:
        if p["id"] in connus or not re.search(r"\w", p.get("message", "")):
            continue
        if p.get("parent_id") and not conf["importer_partages"]:
            continue
        nouveaux.append(convertir(p, pris))
    arts = nouveaux + arts
    completer_videos(arts, cle)
    chemin.write_text(json.dumps(arts, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(len(nouveaux), "nouvelle(s) publication(s)")


if __name__ == "__main__":
    main()
