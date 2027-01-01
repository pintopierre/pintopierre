"""Fabrique le site (dossier public/) à partir de data/articles.json, data/carte.json et des gabarits."""
import json, math, re, shutil, unicodedata
from collections import Counter
from datetime import datetime, timezone
from html import escape as e
from pathlib import Path

from PIL import Image

from videos import numero

R = Path(__file__).parent
OUT = R / "public"
FB = "https://www.facebook.com/PierrePinto68/"
CONF = json.loads((R / "config.json").read_text("utf-8"))
CARTE = json.loads((R / "data/carte.json").read_text("utf-8"))
CIRCO = {c["nom"]: c for c in CARTE["circo"]["communes"]}
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
COURT = "janv. févr. mars avril mai juin juil. août sept. oct. nov. déc.".split()
FLECHE = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 13L13 3M5 3h8v8"/></svg>'
# Décalage (dx, dy) des noms et des ronds quand le centre de la commune ne convient pas
PLACE = {"Mulhouse": (-10, -4), "Riedisheim": (20, 0), "Morschwiller-le-Bas": (-14, 0), "Zimmersheim": (2, -20), "Eschentzwiller": (-22, 22), "Brunstatt-Didenheim": (-10, -8), "Bruebach": (8, 2)}


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()).strip("-")


def propre(t):
    t = "".join(c for c in t if unicodedata.category(c) not in ("So", "Cs", "Cf", "Sk") and c not in "\ufe0f\u20e3")
    return " ".join(re.sub(r"https?://\S+", "", t).replace("#", "").split())


def court(t, n):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def resume(a, n=170):
    """Description : la suite du texte, sans répéter le titre."""
    brut = re.sub(r"(?:\s*(?:#\w+|[^\w\s#.!?»)%€]+))+\s*$", "", " ".join(a["texte"]))  # mots-dièse de fin
    t, ti = propre(brut), a["titre"].replace("\u00a0", " ").rstrip("…").strip()
    if not a["titre"].endswith("…") and t.startswith(ti):
        t = t[len(ti):].lstrip(" .!?:–-»")
    return court(t, n)


def titre_entier(a, n=125):
    """Rétablit la fin d'un titre coupé par « … » quand la première phrase reste assez courte."""
    if not a["titre"].endswith("…") or not a["texte"]:
        return a["titre"]
    t = propre(a["texte"][0])
    if not t.startswith(a["titre"].rstrip("…").strip()):
        return a["titre"]
    phrase = re.split(r"(?<=[.!?…])\s", t[len(a["titre"]) - 1:], maxsplit=1)[0]
    t = (t[:len(a["titre"]) - 1] + phrase).strip()
    return t.rstrip(".") if len(t) <= n else a["titre"]


def date_txt(j):
    return f"{'1er' if j[8:] == '01' else int(j[8:])} {MOIS[int(j[5:7]) - 1]} {j[:4]}"


def page(titre, desc, corps, base, actif="", image="", classe=""):
    robots = "" if CONF["indexer"] else '<meta name="robots" content="noindex">\n'
    og = f'<meta property="og:image" content="{CONF["domaine"]}/{e(image or "static/portrait.jpg")}">'
    liens = [("actualites/", "Actualités"), ("sur-le-terrain/", "Sur le terrain"), ("conseil-municipal/", "Mes mandats"), ("presidentielle/", "Présidentielle 2027"), ("parcours/", "Parcours"), ("#contact", "Contact")]
    accueil = base or "./"
    nav = "".join(f'<a href="{(accueil if h[0] == "#" else base) + h}"{" aria-current=page" if h == ("conseil-municipal/" if actif == "m2a/" else actif) else ""}>{t}</a>' for h, t in liens)
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titre)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(titre)}">
<meta property="og:description" content="{e(desc)}">
{og}
{robots}<link rel="icon" href="{base}static/logo.png">
<link rel="stylesheet" href="{base}static/style.css">
<script src="{base}static/site.js"></script>
</head><body class="{classe}"><a class="saut" href="#contenu">Aller au contenu</a>
<header><div class="in"><a class="logo" href="{accueil}"><img src="{base}static/logo.png" width="133" height="54" alt="Pierre Pinto, accueil"></a><button id="menu" type="button" aria-expanded="false">Menu</button><nav aria-label="Menu principal">{nav}</nav></div></header>
{corps}
<footer><div class="in"><span>Pierre Pinto</span><a href="{base}mentions-legales/">Mentions légales et crédits photos</a></div></footer>
</body></html>
"""


def video(a):
    """Adresse Facebook de la vidéo de l'article, s'il y en a une."""
    m = re.search(r"facebook\.com/(?:reel|[^/]+/videos)/(\d+)|fb\.watch/[\w-]+", a.get("lien") or "")
    if m:
        return a["lien"]
    return f'https://www.facebook.com/PierrePinto68/videos/{a["video"]}/' if a.get("video") else ""


def fichier_video(a):
    """Nom du fichier vidéo hébergé sur le site, s'il a été copié (voir videos.py)."""
    n = numero(a)
    return f"{n}.mp4" if n and (R / "videos" / f"{n}.mp4").exists() else ""


LECTURE = '<span class="lecture" aria-hidden="true"><svg viewBox="0 0 24 24"><path fill="currentColor" d="M8 5.5v13l11-6.5z"/></svg></span>'


def carte_article(a, base, une=False):
    if a.get("photo"):
        vue = f'<div class="vue"><img src="{base}vignettes/{e(a["photo"])}" width="960" height="720" alt=""{"" if une else " loading=lazy"}>{LECTURE if video(a) else ""}</div>'
    else:
        vue = f'<div class="vue sans"><span>{e(a["theme"])}</span></div>'
    return (f'<article class="art-c{" une" if une else ""}" data-theme="{e(a["theme"])}">{vue}<div class="corps"><div class="meta"><b>{e(a["theme"])}</b><span>{e(a["date"] or "")}</span></div>'
            f'<h3><a href="{base}actualites/{a["id"]}/">{e(a["titre"])}</a></h3><p>{e(resume(a, 320 if une else 170))}</p><div class="lire">Lire l’article{FLECHE}</div></div></article>')


def carte_etape(a, base):
    s = a["etape"]
    img = f'<img src="{base}vignettes/{e(a["photo"])}" width="84" height="72" alt="" loading="lazy">' if a.get("photo") else ""
    return (f'<li class="etape{"" if img else " nue"}" data-l="{" ".join(slug(l) for l in s["lieux"])}"><div class="jour"><b>{int(s["date"][8:])}</b>{COURT[int(s["date"][5:7]) - 1]}</div>'
            f'<div><h3><a href="{base}actualites/{a["id"]}/">{e(s["titre"])}</a></h3><p>{e(" et ".join(s["lieux"]))}</p></div>{img}</li>')


def dessin_circo(etapes, base):
    c = CARTE["circo"]
    nb = Counter(l for a in etapes for l in a["etape"]["lieux"] if l in CIRCO)
    pos = {n: (x["x"] + PLACE.get(n, (0, 0))[0], x["y"] + PLACE.get(n, (0, 0))[1]) for n, x in CIRCO.items()}
    svg = "".join(f'<path class="ctx" d="{d}"/>' for d in c["contexte"])
    svg += "".join(f'<path class="com{" vu" if nb[n] else ""}" data-c="{slug(n)}" d="{x["d"]}"/>' for n, x in CIRCO.items())
    svg += f'<path class="contour" d="{c["contour"]}"/>'
    # Le trajet, commune après commune, dans l'ordre des dates
    suite = []
    for a in sorted(etapes, key=lambda a: a["etape"]["date"]):
        for l in a["etape"]["lieux"]:
            if l in CIRCO and (not suite or suite[-1] != l):
                suite.append(l)
    traits = ""
    for p, q in sorted({tuple(sorted(x)) for x in zip(suite, suite[1:])}):
        (x1, y1), (x2, y2) = pos[p], pos[q]
        traits += f"M{x1} {y1}Q{(x1 + x2) / 2 + (y2 - y1) * .18:.0f} {(y1 + y2) / 2 - (x2 - x1) * .18:.0f} {x2} {y2}"
    svg += f'<path class="route" d="{traits}"/>'
    for n in CIRCO:
        x, y = pos[n]
        if nb[n]:
            r = round(15 + 3.2 * math.sqrt(nb[n]))
            svg += (f'<g class="rond" role="button" tabindex="0" data-c="{slug(n)}" aria-label="{e(n)} : {nb[n]} déplacement{"s" if nb[n] > 1 else ""}"><circle cx="{x}" cy="{y}" r="{r}"/><text x="{x}" y="{y}" dy=".36em">{nb[n]}</text></g>'
                    f'<text class="nom" data-c="{slug(n)}" x="{x}" y="{y + r + 19}">{e(n)}</text>')
        else:
            svg += f'<text class="nom non" x="{x}" y="{y + 5}">{e(n)}</text>'
    return (f'<div class="carte" data-page="{base}sur-le-terrain/"><svg viewBox="0 0 {c["w"]} {c["h"]}" role="group" aria-label="Carte de la 5e circonscription du Haut-Rhin">{svg}</svg>'
            f'<div class="legende"><span>Le chiffre indique le nombre de déplacements.</span><label><input type="checkbox" id="relier" checked>Relier les étapes</label></div></div>'), nb


def dessin_alsace(nb):
    c = CARTE["alsace"]
    svg = "".join(f'<path class="dep" d="{d}"/>' for d in c["depts"]) + f'<path class="ici" d="{c["circo"]}"/>'
    x0, y0 = c["villes"]["Mulhouse"]
    svg += f'<text class="i" x="{x0 + 52}" y="{y0 + 40}">5e circo</text>'
    for n in nb:
        if n not in c["villes"]:
            continue
        x, y = c["villes"][n]
        g = x > c["w"] * .55 or n == "Colmar"
        bas = n.startswith("Masevaux")
        svg += f'<circle class="pt" cx="{x}" cy="{y}" r="{11 + 2 * nb[n]}"/><text x="{x - 30 if bas else x + (-22 if g else 22)}" y="{y + (44 if bas else 9)}"{" class=g" if g else ""}>{e(n.replace("-Niederbruck", ""))}</text>'
    return f'<div class="als"><svg viewBox="0 0 {c["w"]} {c["h"]}" style="display:block;width:100%;height:auto;font-family:Figtree,sans-serif;font-weight:600" role="img" aria-label="Carte de l’Alsace avec les déplacements hors de la circonscription">{svg}</svg></div>'


def ecrire(chemin, texte):
    p = OUT / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texte, "utf-8")


def vignette(a):
    """Recadre la photo en 4/3 autour de son point important."""
    im = Image.open(R / "data/photos" / a["photo"])
    fx, fy = a.get("foyer") or [.5, .36]
    w, h = im.size
    lw, lh = (w, w / 1.3333) if w / h < 1.3333 else (h * 1.3333, h)
    x, y = min(max(fx * w - lw / 2, 0), w - lw), min(max(fy * h - lh * .45, 0), h - lh)
    (OUT / "vignettes").mkdir(exist_ok=True)
    im.crop((int(x), int(y), int(x + lw), int(y + lh))).resize((960, 720), Image.LANCZOS).save(OUT / "vignettes" / a["photo"], quality=80, progressive=True)


def lier(p):
    p = re.sub(r"(https?://[^\s<)]+)", lambda m: f'<a href="{m[1]}">{court(re.sub("^https?://(www.)?", "", m[1]), 48)}</a>', e(p))
    return p.replace("\n", "<br>")


def onglets(base, programme=False):
    """La campagne / Le programme : rien tant que le programme n'est pas dans config.json."""
    if not CONF.get("programme"):
        return ""
    return "".join(['<div class="filtres">'] + [f'<a class="puce" href="{base}{u}"{" aria-current=page" if on else ""}>{t}</a>' for u, t, on in (("presidentielle/", "La campagne", not programme), ("presidentielle/programme/", "Le programme", programme))] + ["</div>"])


def campagne(base, page_dediee=False):
    """Mosaïque présidentielle : compte à rebours, prochain rendez-vous (config.json) et liens vers les deux sites officiels."""
    mlp, rn = "https://marinelepen.com", "https://rassemblementnational.fr"

    def tuile(classe, titre, texte, lien, site="", photo=""):
        img = f'<img src="{base}static/campagne/{photo}.jpg" loading="lazy" alt="">' if photo else ""
        return f'<a class="tuile {classe}{" image" if photo else ""}" href="{lien}">{img}<h3>{titre}</h3><p>{texte}</p><span class="site"><span>{site.replace("rassemblementnational", "rassemblement<wbr>national")}</span>{FLECHE}</span></a>'
    rdv = next((r for r in CONF.get("rendez_vous", []) if datetime.fromisoformat(r["fin"]) > datetime.now(timezone.utc)), None)
    jj = (f'<div class="tuile jj{"" if rdv else " seule"}"><div><h3>Avec Marine Le Pen</h3><p class="rebours" hidden><b></b> <span></span></p><p>Premier tour le dimanche 11 avril, second tour le dimanche 25 avril.</p></div>'
          f'<img src="{base}static/campagne/marine-pierre.jpg" loading="lazy" alt="Marine Le Pen et Pierre Pinto"></div>')
    ancre = ("" if page_dediee else base + "presidentielle/") + "#circo"
    return ('<div class="mosaique">' + jj
            + (tuile("large", e(rdv["titre"]), e(rdv["texte"]), e(rdv["lien"]), "S’inscrire", "meeting") if rdv else "")
            + tuile("large", "Rejoindre la campagne", "Devenez volontaire pour Marine Le Pen.", mlp + "/aider", "marinelepen.com", "equipe")
            + tuile("or", "Faire un don", "Aidez Marine Le Pen dans sa campagne.", mlp + "/don", "marinelepen.com")
            + tuile("", "Militer dans la 5e", "Collages, marchés, tractages : rejoignez-moi.", ancre, "Près de chez vous", "collage")
            + tuile("bleue", "Adhérer", "Rejoignez le Rassemblement National.", "https://adhesions.rassemblementnational.fr/", "rassemblementnational.fr")
            + tuile("blanche", "Ses déplacements", "Les réunions publiques et rendez-vous à venir.", mlp + "/deplacements", "marinelepen.com")
            + tuile("or", "Les communiqués", "Les positions du mouvement.", rn + "/communiques", "rassemblementnational.fr")
            + tuile("blanche", "Les pétitions", "Signez les pétitions en cours.", rn + "/petitions", "rassemblementnational.fr") + "</div>")


BILAN = "https://heyzine.com/flip-book/771916359b.html"


def page_conseil(c, arts, adr):
    """Page d'une assemblée : interventions et votes, séance par séance (data/conseils.json)."""
    par_id = {a["id"]: a for a in arts}
    lien = lambda i: f"../actualites/{i}/"
    total = Counter()
    blocs = ""
    for s in c["seances"]:
        j = s["date"]
        quand = date_txt(j) if len(j) == 10 else f"{MOIS[int(j[5:7]) - 1].capitalize()} {j[:4]}"
        inter = ""
        for x in s.get("interventions", []):
            a = par_id.get(x["article"], {})
            total["interventions"] += 1
            vue = f'<div class="vue"><img src="../vignettes/{e(a["photo"])}" width="960" height="720" alt="" loading="lazy">{LECTURE if video(a) else ""}</div>' if a.get("photo") else ""
            inter += f'<li data-v="interventions">{vue}<div><h3><a href="{lien(x["article"])}">{e(x["titre"])}</a></h3><p>{e(x["texte"])}</p></div></li>'
        votes = ""
        for k, nom in (("pour", "Pour"), ("abstention", "Abstention"), ("contre", "Contre")):
            l = s.get(k, [])
            total[k] += len(l)
            if l:
                votes += f'<div class="vote {k}" data-v="{k}"><b>{nom}</b><ul>' + "".join(f'<li><a href="{lien(x[1])}">{e(x[0])}</a></li>' if isinstance(x, list) else f"<li>{e(x)}</li>" for x in l) + "</ul></div>"
        blocs += (f'<section class="seance"><header><h2>{quand}</h2>' + (f'<p>{e(s["note"])}</p>' if s.get("note") else "") + (f'<a href="{lien(s["resume"])}">Lire ma publication</a>' if s.get("resume") else "") + "</header><div>"
                  + (f'<ul class="inter">{inter}</ul>' if inter else "") + (f'<div class="votes">{votes}</div>' if votes else "") + "</div></section>")
    noms = (("", "Tout"), ("interventions", "Mes interventions"), ("pour", "Votes pour"), ("abstention", "Abstentions"), ("contre", "Votes contre"))
    puces = "".join(f'<button type="button" class="puce" data-f="{k}" aria-pressed="{str(not k).lower()}">{t}{f" ({total[k]})" if k else ""}</button>' for k, t in noms if not k or total[k])
    ranges = (R / "data/conseils.json").read_text("utf-8")
    # Actualités : ce qui parle de l'assemblée depuis l'élection et n'est pas déjà rangé dans une séance
    neuf = [a for a in arts if a["tri"][:10] >= ("2026-03-27" if a.get("photo") else c["seances"][0]["date"]) and a["id"] not in ranges and a["theme"] != "5e circonscription" and "bilan-municipal" not in " ".join(a["texte"]) and (a["theme"] == c.get("theme") or re.search(c["recherche"], " ".join(a["texte"]), re.I))][:6]
    suite = f'<section class="bande" id="actus"><div class="in"><div class="tete"><h2>{e(c["actus"])}</h2><a class="btn vide" href="../actualites/#{c["ancre"]}">Toutes les actualités</a></div><div class="grille">{"".join(carte_article(a, "../") for a in neuf)}</div></div></section>' if neuf else ""
    parties = "".join(f'<a href="../{u}"{" aria-current=page" if u == adr else ""}>{t}</a>' for u, t in (("conseil-municipal/", "Conseil municipal"), ("m2a/", "Agglomération m2A")))
    sauts = '<a href="#votes">Interventions et votes</a>' + ('<a href="#actus">Actualités</a>' if neuf else "") + '<a href="#bilan">Bilan 2026</a>'
    bilan = (f'<section class="bande bilan" id="bilan"><div class="in"><a class="livret" href="{BILAN}" aria-label="Feuilleter le bilan municipal 2026"><img src="../static/conseils/bilan.jpg" width="921" height="1305" loading="lazy" alt="Couverture du bilan municipal 2026"></a>'
             f'<div><h2>Le bilan municipal 2026</h2><p>Neuf mois de mandat à Mulhouse et à m2A : finances, sécurité, commerces, quartiers, propositions et votes. Le livret complet des trois élus du groupe.</p><div class="act"><a class="btn" href="{BILAN}">Feuilleter le bilan</a><a class="btn vide" href="https://www.rassemblementpourmulhouse.fr/rassemblement-pour-mulhouse-bilan-municipal-2026">Le télécharger en PDF</a></div></div></div></section>')
    return (f'<main id="contenu"><section class="ouvre conseil"><div class="in"><div><div class="parties" role="navigation" aria-label="Mes mandats">{parties}</div><h1>{e(c["titre"])}</h1><p>{e(c["intro"])}</p><div class="sauts">{sauts}</div></div><img src="../static/conseils/{c["photo"]}" alt="{e(c["alt"])}"></div></section>'
            f'<section class="bande" id="votes"><div class="in"><div class="tete"><h2>Mes interventions et {c["sujet"].lower()}</h2></div><div class="filtres" id="filtre-votes" role="group" aria-label="Filtrer">{puces}</div><div id="seances">{blocs}</div>'
            f'<p class="precision">Sélection établie à partir de mes publications et du bilan de notre groupe. Elle ne reprend pas toutes les délibérations.</p></div></section>{suite}{bilan}</main>')


def main():
    arts = json.loads((R / "data/articles.json").read_text("utf-8"))
    for a in arts:
        a["titre"] = re.sub(r" (?=[?!:;»])", "\u00a0", titre_entier(a))
    arts.sort(key=lambda a: a["tri"], reverse=True)
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(R / "static", OUT / "static")
    shutil.copytree(R / "data/photos", OUT / "photos", ignore=shutil.ignore_patterns(".gitkeep"))
    if (R / "videos").exists():
        shutil.copytree(R / "videos", OUT / "videos", ignore=shutil.ignore_patterns("*.brut"))
    for a in arts:
        if a.get("photo"):
            vignette(a)

    etapes = sorted((a for a in arts if a.get("etape")), key=lambda a: (a["etape"]["date"], a["tri"]), reverse=True)
    ici = [a for a in etapes if any(l in CIRCO for l in a["etape"]["lieux"])]
    alsace = [a for a in etapes if a not in ici and a["etape"]["lieux"][0] in CARTE["alsace"]["villes"]]
    loin = [a for a in etapes if a not in ici and a not in alsace]

    svg, nb = dessin_circo(ici, "")
    phrase = f"{len(ici)} déplacements dans {len([n for n in CIRCO if nb[n]])} communes de la 5e circonscription du Haut-Rhin, depuis mars 2026."
    acc = (R / "gabarits/accueil.html").read_text("utf-8")
    for cle, val in {"LISTE": "".join(carte_article(a, "", i == 0) for i, a in enumerate(arts[:5])), "RESUME": phrase, "CARTE": svg, "CAMPAGNE": campagne(""),
                     "ETAPES": "".join(carte_etape(a, "") for a in ici[:5])}.items():
        acc = acc.replace("{{" + cle + "}}", val)
    ecrire("index.html", page("Pierre Pinto, conseiller municipal de Mulhouse", "Site de Pierre Pinto, conseiller municipal de Mulhouse et conseiller d’agglomération m2A.", acc, "", classe="accueil"))

    # Page de la carte
    svg, nb = dessin_circo(ici, "../")
    mois = list(dict.fromkeys(a["etape"]["date"][:7] for a in ici))
    liste = "".join(f'<section><h2 class="mois">{MOIS[int(m[5:]) - 1].capitalize()} {m[:4]}</h2><ul class="etapes">{"".join(carte_etape(a, "../") for a in ici if a["etape"]["date"][:7] == m)}</ul></section>' for m in mois)
    puces = '<button type="button" class="puce" data-c="" aria-pressed="true">Toutes</button>' + "".join(f'<button type="button" class="puce" data-c="{slug(n)}" aria-pressed="false">{e(n)} ({k})</button>' for n, k in nb.most_common())
    hors = f'<h3 class="mois">Au-delà de l’Alsace</h3><ul class="etapes">{"".join(carte_etape(a, "../") for a in loin)}</ul>' if loin else ""
    corps = (f'<main id="contenu" class="pagecarte"><section class="bande"><div class="in"><div class="tete"><div><h1 style="font-size:clamp(36px,5.4vw,60px)">Sur le terrain</h1><p>{phrase} Choisissez une commune sur la carte ou ci-dessous.</p></div></div>'
             f'<div class="filtres" id="communes" role="group" aria-label="Filtrer par commune">{puces}</div><div class="duo"><div id="liste">{liste}</div><div class="fixe">{svg}</div></div></div></section>'
             f'<section class="bande ailleurs"><div class="in"><div class="tete"><h2>Ailleurs en Alsace</h2></div><div class="duo">{dessin_alsace(Counter(l for a in alsace for l in a["etape"]["lieux"]))}<div><ul class="etapes">{"".join(carte_etape(a, "../") for a in alsace)}</ul>{hors}</div></div></div></section></main>')
    ecrire("sur-le-terrain/index.html", page("Sur le terrain | Pierre Pinto", phrase, corps, "../", "sur-le-terrain/"))

    # Toutes les actualités
    themes = ["Tout"] + [t for t, _ in Counter(a["theme"] for a in arts).most_common()]
    nombre = Counter(a["theme"] for a in arts)
    boutons = "".join(f'<button type="button" class="puce" data-t="{e(t)}" aria-pressed="{str(t == "Tout").lower()}">{e(t)} ({nombre[t] or len(arts)})</button>' for t in themes)
    ecrire("actualites/index.html", page("Actualités | Pierre Pinto", "Toutes les actualités de Pierre Pinto.",
           f'<main id="contenu"><div class="bandeau" style="background-image:url(../static/paysages/reunion.jpg);background-position:50% 47%"><div class="in"><h1>Actualités</h1></div></div><div class="bande haut"><div class="in"><div class="filtres" id="themes" role="group" aria-label="Filtrer les actualités">{boutons}<input id="cherche" type="search" placeholder="Rechercher" aria-label="Rechercher dans les actualités"></div>'
           f'<div id="national" hidden>{campagne("../")}</div><div class="grille" id="toutes">{"".join(carte_article(a, "../") for a in arts)}</div><p class="rien" id="rien" hidden>Aucune actualité ne correspond à cette recherche.</p><div class="centre"><button type="button" class="btn vide" id="plus" hidden style="background:none;border:0;font:600 17px Figtree,sans-serif;cursor:pointer">Afficher plus</button></div></div></div></main>', "../", "actualites/"))

    # Présidentielle
    suivi = [a for a in arts if re.search(r"Marine|présidentielle", " ".join([a["titre"]] + a["texte"]))][:6]
    ecrire("presidentielle/index.html", page("Présidentielle 2027 | Pierre Pinto", "La campagne présidentielle de Marine Le Pen dans la 5e circonscription du Haut-Rhin, avec Pierre Pinto.",
           f'<main id="contenu"><div class="bandeau" style="background-image:url(../static/paysages/mulhouse.jpg)"><div class="in"><h1>Présidentielle 2027</h1></div></div>'
           f'<section class="bande marine"><div class="in">{onglets("../")}{campagne("../", True)}</div></section>'
           f'<section class="bande" id="circo"><div class="in"><div class="ancre"><img src="../static/portrait.jpg" width="1000" height="1000" alt="Portrait de Pierre Pinto"><div><h2>La campagne dans la 5e circonscription</h2><p>Responsable RN de la 5e circonscription du Haut-Rhin, j’ai porté nos couleurs aux législatives de 2022 puis de 2024, avec une qualification au second tour et près de 33 % des suffrages.</p><p>Tractages, marchés, collages, réunions : vous voulez donner un coup de main près de chez vous ? Écrivez-moi.</p><div class="act"><a class="btn" href="mailto:pintopierre.contact@gmail.com?subject=Je%20veux%20aider%20dans%20la%205e%20circonscription">Militer à mes côtés</a><a class="btn vide" href="../sur-le-terrain/">Voir la carte du terrain</a></div></div></div></div></section>'
           f'<section class="bande voter"><div class="in"><h2>Préparer son vote</h2><ul><li><a href="https://www.service-public.gouv.fr/particuliers/vosdroits/services-en-ligne-et-formulaires/ISE"><b>Vérifier son inscription</b><span>Votre inscription sur les listes électorales et votre bureau de vote, sur service-public.gouv.fr.</span>{FLECHE}</a></li><li><a href="https://www.maprocuration.gouv.fr/"><b>Faire une procuration</b><span>Absent le 11 ou le 25 avril ? La demande commence sur maprocuration.gouv.fr.</span>{FLECHE}</a></li></ul></div></section>'
           f'<section class="bande"><div class="in"><div class="tete"><h2>Mes actualités de campagne</h2><a class="btn vide" href="../actualites/#national">Toute l’actualité nationale</a></div><div class="grille">{"".join(carte_article(a, "../") for a in suivi)}</div></div></section></main>',
           "../", "presidentielle/"))

    prog = CONF.get("programme")
    if prog:
        corps = "".join(f'<article><h2>{e(t["titre"])}</h2><ul>{"".join(f"<li>{e(x)}</li>" for x in t["mesures"])}</ul></article>' for t in prog["themes"])
        ecrire("presidentielle/programme/index.html", page("Le programme de Marine Le Pen | Pierre Pinto", "Le programme présidentiel de Marine Le Pen, thème par thème.",
               f'<main id="contenu"><div class="bandeau" style="background-image:url(../../static/paysages/mulhouse.jpg)"><div class="in"><h1>Le programme</h1></div></div><section class="bande haut"><div class="in">{onglets("../../", True)}<div class="programme">{corps}</div><a class="btn" href="{e(prog["lien"])}">Lire le programme complet</a></div></section></main>', "../../", "presidentielle/"))

    for i, a in enumerate(arts):
        img = f'<img class="photo" src="../../photos/{e(a["photo"])}" alt="">' if a.get("photo") else ""
        vid = video(a)
        if vid:
            w, h = Image.open(R / "data/photos" / a["photo"]).size if a.get("photo") else (720, 1280)
            fond = f'<img src="../../photos/{e(a["photo"])}" alt="">' if a.get("photo") else ""
            img = f'<div class="video{" haute" if h > w * 1.1 else ""}" style="aspect-ratio:{w}/{h};--r:{w / h:.3f}"><button type="button" {f"""data-fichier="../../videos/{fichier_video(a)}\"""" if fichier_video(a) else f"""data-video="{e(vid)}\""""}>{fond}{LECTURE}<span class="dire">Lire la vidéo</span></button></div>'
        lien, nom = (a["lien"], "Voir la publication sur Facebook" if a["source"] == "facebook" else "Voir la vidéo sur Facebook") if a.get("lien") else (FB, "Voir ma Page Facebook")
        lieux = [l for l in (a.get("etape") or {}).get("lieux", []) if l in CIRCO]
        lieux = f'<div class="lieux">{"".join(f"""<a href="../../sur-le-terrain/#{slug(l)}">{e(l)} sur la carte</a>""" for l in lieux)}</div>' if lieux else ""
        autres = [b for b in arts[i + 1:] + arts[:i] if b["theme"] == a["theme"]][:3]
        ecrire(f'actualites/{a["id"]}/index.html', page(a["titre"] + " | Pierre Pinto", resume(a, 155),
               f'<main id="contenu"><article class="bande" style="padding-top:32px"><div class="art"><a class="retour" href="../">Toutes les actualités</a><h1>{e(a["titre"])}</h1><div class="meta" style="margin-bottom:28px"><b>{e(a["theme"])}</b><span>{e(a["date"] or "")}</span></div><div class="{"cote" if "video haute" in img else ""}">{img}<div>{"" if "video haute" in img else lieux}'
               f'{"".join(f"<p>{lier(p)}</p>" for p in a["texte"])}{lieux if "video haute" in img else ""}<a class="{"discret" if vid else "btn"}" href="{e(lien)}">{nom}</a></div></div></div></article>'
               f'<section class="bande" style="background:var(--voile)"><div class="in"><div class="tete"><h2>À lire aussi</h2></div><div class="grille">{"".join(carte_article(b, "../../") for b in autres)}</div></div></section></main>',
               "../../", "actualites/", f'vignettes/{a["photo"]}' if a.get("photo") else ""))

    conseils = json.loads((R / "data/conseils.json").read_text("utf-8"))
    for cle, adr in (("municipal", "conseil-municipal/"), ("m2a", "m2a/")):
        c = conseils[cle]
        ecrire(adr + "index.html", page(f'{c["titre"]} | Pierre Pinto', f'{c["titre"]} : les interventions et les votes de Pierre Pinto, séance par séance.', page_conseil(c, arts, adr), "../", adr, "static/conseils/" + c["photo"]))
    ecrire("parcours/index.html", page("Mon parcours | Pierre Pinto", "Aide-soignant, conseiller municipal de Mulhouse et conseiller d’agglomération m2A : le parcours de Pierre Pinto.", (R / "gabarits/parcours.html").read_text("utf-8"), "../", "parcours/", "static/parcours/conseil.jpg"))
    ecrire("mentions-legales/index.html", page("Mentions légales | Pierre Pinto", "Mentions légales du site de Pierre Pinto.", (R / "gabarits/mentions-legales.html").read_text("utf-8"), "../"))
    urls = ["", "actualites/", "sur-le-terrain/", "presidentielle/", "parcours/", "conseil-municipal/", "m2a/"] + (["presidentielle/programme/"] if CONF.get("programme") else []) + [f'actualites/{a["id"]}/' for a in arts]
    ecrire("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{CONF['domaine']}/{u}</loc></url>" for u in urls) + "</urlset>")
    ecrire("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {CONF['domaine']}/sitemap.xml\n")
    print(len(arts), "articles,", len(ici), "déplacements dans la circonscription,", len(alsace), "ailleurs en Alsace,", len(loin), "plus loin")


if __name__ == "__main__":
    main()
