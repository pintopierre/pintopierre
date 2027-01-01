"""Copie les vidéos de la Page dans la « réserve » GitHub (release « videos ») en version légère, puis les remet dans videos/ pour la mise en ligne."""
import json, os, re, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

R = Path(__file__).parent
V = R / "videos"
TOUR = 45  # nombre maximum de nouvelles vidéos par passage


def numero(a):
    m = re.search(r"/(?:reel|videos)/(\d+)", a.get("lien") or "")
    return m[1] if m else a.get("video") or ""


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True, cwd=R)


def main():
    cle = os.environ.get("FB_PAGE_TOKEN", "").strip()
    V.mkdir(exist_ok=True)
    arts = json.loads((R / "data/articles.json").read_text("utf-8"))
    voulues = [n for n in dict.fromkeys(numero(a) for a in sorted(arts, key=lambda a: a["tri"], reverse=True)) if n]
    vue = gh("release", "view", "videos", "--json", "assets", "-q", ".assets[].name")
    if vue.returncode:
        gh("release", "create", "videos", "--title", "Vidéos du site", "--notes", "Réserve utilisée par la mise à jour automatique. Ne pas supprimer.", "--latest=false")
    la = {n.removesuffix(".mp4") for n in vue.stdout.split()}
    for n in [n for n in voulues if n not in la][:TOUR]:
        try:
            req = urllib.request.Request(f"https://graph.facebook.com/v27.0/{n}?fields=source", headers={"Authorization": f"Bearer {cle}"})
            with urllib.request.urlopen(req, timeout=60) as r:
                src = json.loads(r.read()).get("source")
            if not src:
                print(n, "pas de fichier fourni par Facebook")
                continue
            brut, fin = V / f"{n}.brut", V / f"{n}.mp4"
            with urllib.request.urlopen(src, timeout=300) as r, open(brut, "wb") as f:
                while bloc := r.read(1 << 20):
                    f.write(bloc)
            p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(brut), "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264", "-preset", "medium", "-crf", "27", "-maxrate", "1600k", "-bufsize", "3200k",
                                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(fin)], capture_output=True, text=True)
            brut.unlink()
            if p.returncode:
                print(n, "conversion impossible :", p.stderr[:200])
                fin.unlink(missing_ok=True)
                continue
            envoi = gh("release", "upload", "videos", str(fin), "--clobber")
            print(n, fin.stat().st_size // 1024, "Ko", "" if not envoi.returncode else envoi.stderr[:200])
        except urllib.error.HTTPError as err:
            try:
                print(n, err.code, json.loads(err.read())["error"]["message"][:200])
            except (ValueError, KeyError):
                print(n, "refus", err.code)
        except (OSError, ValueError) as err:
            print(n, type(err).__name__)
    print(gh("release", "download", "videos", "--dir", str(V), "--skip-existing").stderr[:300])
    for f in V.glob("*.mp4"):
        if f.stem not in voulues:
            f.unlink()
    t = list(V.glob("*.mp4"))
    print(len(t), "vidéos sur", len(voulues), ":", sum(f.stat().st_size for f in t) // 1048576, "Mo")


if __name__ == "__main__":
    main()
