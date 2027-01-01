"""Repère dans une publication un déplacement de Pierre Pinto : une formule de présence et une commune d'Alsace."""
import json, re
from pathlib import Path

CARTE = json.loads((Path(__file__).parent / "data/carte.json").read_text("utf-8"))
CIRCO = {c["nom"] for c in CARTE["circo"]["communes"]}
ALIAS = {"Brunstatt": "Brunstatt-Didenheim", "Didenheim": "Brunstatt-Didenheim", "BrunstattDidenheim": "Brunstatt-Didenheim",
         "Morschwiller": "Morschwiller-le-Bas", "Masevaux": "Masevaux-Niederbruck"}
PRESENCE = re.compile(r"\bprésents?\b|j[’']ai (?:participé|assisté|pris part)|plaisir d|(?:ravi|heureux|fier) d|de passage|"
                      r"retour en images|je me suis rendu|\bvisite d|sur les? marchés?|belle (?:soirée|découverte|ambiance|fête)", re.I)
EXCLU = re.compile(r"conseil municipal|conseil d[’']agglomération|rendez-vous (?:à|le)|rejoignez-nous à", re.I)


def reperer(texte, titre, jour):
    if not PRESENCE.search(texte) or EXCLU.search(texte[:160]):
        return None
    lieux = []
    for nom in sorted(list(CARTE["alsace"]["villes"]) + list(ALIAS), key=len, reverse=True):
        if re.search(r"(?:#|\bà |\bde |\bd[’']|\bet de |\bet )#?" + re.escape(nom) + r"(?![\w-])", texte):
            n = ALIAS.get(nom, nom)
            if n not in lieux and not any(nom in l for l in lieux):
                lieux.append(n)
    dans = [l for l in lieux if l in CIRCO]
    lieux = (dans or lieux)[:2]
    return {"lieux": lieux, "date": jour, "titre": titre} if lieux else None
