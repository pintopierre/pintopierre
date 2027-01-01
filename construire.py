"""Fabrique le site (dossier public/) à partir de data/articles.json et des gabarits."""
import json, shutil
from html import escape as e
from pathlib import Path

R = Path(__file__).parent
OUT = R / "public"
FB = "https://www.facebook.com/PierrePinto68/"
CONF = json.loads((R / "config.json").read_text("utf-8"))


def page(titre, desc, corps, base, script=""):
    robots = "" if CONF["indexer"] else '<meta name="robots" content="noindex">\n'
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titre)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(titre)}">
<meta property="og:description" content="{e(desc)}">
{robots}<link rel="icon" href="{base}static/logo.png">
<link rel="stylesheet" href="{base}static/style.css">
</head><body>
<header><div class="in"><a class="logo" href="{base or './'}"><img src="{base}static/logo.png" width="148" height="60" alt="Pierre Pinto, accueil"></a><nav aria-label="Menu principal"><a href="{base or './'}">Accueil</a><a href="{base}#engagement">Engagement</a><a href="{base}actualites/">Actualités</a><a href="{base}#contact">Contact</a></nav></div></header>
{corps}
<footer><div class="in"><span>Pierre Pinto, Mulhouse</span><a href="{base}mentions-legales/">Mentions légales</a></div></footer>
{script}</body></html>
"""


def court(t, n):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def meta(a):
    return f'<span class="meta">{e(", ".join(x for x in (a["theme"], a["date"]) if x))}</span>'


def carte(a, base):
    img = f'<img src="{base}photos/{e(a["photo"])}" alt="" loading="lazy">' if a.get("photo") else ""
    return (f'<a href="{base}actualites/{a["id"]}/" data-theme-article="{e(a["theme"])}">{img}{meta(a)}'
            f'<h3>{e(a["titre"])}</h3><p>{e(court(a["texte"][0], 150))}</p></a>')


def ecrire(chemin, texte):
    p = OUT / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texte, "utf-8")


FILTRE = """<script>
const bar=document.getElementById('bar'),cartes=[...document.querySelectorAll('[data-theme-article]')];
bar.addEventListener('click',ev=>{const b=ev.target.closest('button');if(!b)return;
for(const x of bar.children)x.setAttribute('aria-pressed',x===b);
for(const c of cartes)c.hidden=b.dataset.c!=='Tout'&&c.dataset.themeArticle!==b.dataset.c});
</script>
"""


def main():
    arts = json.loads((R / "data/articles.json").read_text("utf-8"))
    arts.sort(key=lambda a: a["tri"], reverse=True)
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(R / "static", OUT / "static")
    shutil.copytree(R / "data/photos", OUT / "photos", ignore=shutil.ignore_patterns(".gitkeep"))

    acc = (R / "gabarits/accueil.html").read_text("utf-8")
    ecrire("index.html", page("Pierre Pinto, conseiller municipal de Mulhouse",
           "Site de Pierre Pinto, conseiller municipal de Mulhouse et conseiller d’agglomération m2A.",
           acc.replace("{{LISTE}}", "".join(carte(a, "") for a in arts[:9])), ""))

    themes = ["Tout"] + list(dict.fromkeys(a["theme"] for a in arts))
    boutons = "".join(f'<button type="button" data-c="{e(t)}" aria-pressed="{str(t == "Tout").lower()}">{e(t)}</button>' for t in themes)
    ecrire("actualites/index.html", page("Actualités | Pierre Pinto", "Toutes les actualités de Pierre Pinto.",
           f'<main class="band"><div class="in"><h1 class="titre">Actualités</h1><div class="bar" id="bar" role="group" aria-label="Filtrer par thème">{boutons}</div>'
           f'<div id="list">{"".join(carte(a, "../") for a in arts)}</div></div></main>', "../", FILTRE))

    for i, a in enumerate(arts):
        n = arts[(i + 1) % len(arts)]
        img = f'<img src="../../photos/{e(a["photo"])}" alt="">' if a.get("photo") else ""
        lien = a.get("lien") or FB
        bouton = ("Voir la publication sur Facebook" if a["source"] == "facebook" else "Voir la vidéo sur Facebook") if a.get("lien") else "Voir ma Page Facebook"
        texte = "".join(f"<p>{e(p).replace(chr(10), '<br>')}</p>" for p in a["texte"])
        ecrire(f'actualites/{a["id"]}/index.html', page(a["titre"] + " | Pierre Pinto", court(a["texte"][0], 155),
               f'<main class="band"><article class="art"><a class="back" href="../">Toutes les actualités</a><br>{meta(a)}<h1>{e(a["titre"])}</h1>{img}{texte}'
               f'<a class="btn" href="{e(lien)}">{bouton}</a><div class="nx"><span class="meta">Article suivant</span><br><a href="../{n["id"]}/">{e(n["titre"])}</a></div></article></main>', "../../"))

    ecrire("mentions-legales/index.html", page("Mentions légales | Pierre Pinto", "Mentions légales du site de Pierre Pinto.",
           (R / "gabarits/mentions-legales.html").read_text("utf-8"), "../"))
    print(len(arts), "articles")


if __name__ == "__main__":
    main()
