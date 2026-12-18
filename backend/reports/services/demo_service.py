"""
Mode DEMO : résultats simulés et DÉTERMINISTES.

Rien ici n'est de l'intelligence artificielle. Aucun audio n'est réellement
transcrit et aucune photo n'est réellement analysée : les résultats sont
construits à partir de règles simples (mots-clés, nom du fichier) et sont
systématiquement marqués « DEMO ».
"""
import re
import unicodedata

DEMO_LABEL = "DEMO"

# Transcriptions d'exemple (scénario du jury). Choisies selon le nom du fichier audio.
DEMO_TRANSCRIPTS = {
    "inond": "Bonjour, toute la rue est inondée depuis la pluie d'hier, l'eau stagnante entre dans les maisons.",
    "route": "Bonjour, il y a un grand trou sur la route principale, les voitures doivent faire des détours.",
    "lampa": "Bonsoir, le lampadaire de notre rue ne fonctionne plus depuis une semaine, c'est très sombre la nuit.",
    "default": "Bonjour, il y a beaucoup d'ordures devant notre école. Cela fait plusieurs jours et personne n'est intervenu.",
}

CATEGORY_KEYWORDS = {
    "waste": ["ordure", "dechet", "poubelle", "salete", "detritus", "decharge", "canalisation bouch",
              "egout", "assainissement", "fosse", "sachet", "plastique", "mbalit"],
    "flooding": ["inond", "eau stagnante", "eaux stagnantes", "flaque", "submerg", "pluie", "debord", "marecage"],
    "infrastructure": ["route", "nid de poule", "nids de poule", "trou", "chaussee", "pont", "trottoir",
                       "goudron", "fissure", "mur effondre", "batiment", "caniveau casse"],
    "lighting": ["lampadaire", "eclairage", "lumiere", "ampoule", "sombre", "obscur", "poteau electrique"],
}

CRITICAL_KEYWORDS = ["cable electrique", "cable a terre", "fil electrique", "electrocut", "effondr",
                     "eau envahit", "entre dans les maisons", "trou profond", "incendie"]
HIGH_KEYWORDS = ["ecole", "enfant", "eleve", "hopital", "dispensaire", "marche", "plusieurs jours",
                 "semaine", "personne n'est intervenu", "danger"]

# Quelques localités du Sénégal reconnues dans le texte (extraction déterministe, pas d'invention).
KNOWN_PLACES = [
    "Pikine", "Guédiawaye", "Dakar", "Rufisque", "Thiaroye", "Keur Massar", "Parcelles Assainies",
    "Médina", "Grand Yoff", "Yoff", "Ouakam", "Ngor", "Mermoz", "Sacré-Cœur", "Liberté", "HLM",
    "Fass", "Colobane", "Plateau", "Point E", "Fann", "Hann", "Mbao", "Diamniadio", "Thiès",
    "Mbour", "Saint-Louis", "Kaolack", "Ziguinchor", "Touba", "Diourbel", "Louga", "Tambacounda",
    "Kolda", "Matam", "Kédougou", "Sédhiou", "Fatick", "Kaffrine", "Yeumbeul", "Malika", "Cambérène",
]

SERVICE_SUGGESTIONS = {
    "waste": "Service municipal de propreté et de gestion des déchets",
    "infrastructure": "Services techniques municipaux – voirie",
    "flooding": "Services techniques – assainissement et drainage",
    "lighting": "Service municipal de l'éclairage public",
    "other": "Mairie – services techniques",
}

CATEGORY_LABELS = {
    "waste": "Dépôt d'ordures",
    "infrastructure": "Dégradation de la voirie ou d'une infrastructure",
    "flooding": "Inondation / eaux stagnantes",
    "lighting": "Éclairage public défaillant",
    "other": "Problème du cadre de vie",
}

RECOMMENDATIONS = {
    "waste": "Planifier l'enlèvement des déchets et vérifier la régularité de la collecte dans la zone.",
    "infrastructure": "Sécuriser la zone (signalisation) puis programmer une inspection technique.",
    "flooding": "Évaluer le drainage de la zone et programmer le pompage ou le curage des caniveaux.",
    "lighting": "Programmer une vérification technique du point lumineux signalé.",
    "other": "Faire vérifier la situation sur place par un agent avant toute intervention.",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def classify_text(text: str):
    """Classification par mots-clés. Retourne (catégorie|None, nombre de correspondances)."""
    norm = normalize(text)
    best, best_hits = None, 0
    for cat, words in CATEGORY_KEYWORDS.items():
        hits = sum(1 for w in words if w in norm)
        if hits > best_hits:
            best, best_hits = cat, hits
    return best, best_hits


def severity_from_text(text: str, category: str | None) -> str:
    norm = normalize(text)
    if any(k in norm for k in CRITICAL_KEYWORDS):
        return "critical"
    if any(k in norm for k in HIGH_KEYWORDS):
        return "high"
    return "medium" if category else "low"


def extract_place(text: str) -> str | None:
    """Retourne une localité citée explicitement dans le texte (jamais devinée)."""
    norm = normalize(text)
    for place in sorted(KNOWN_PLACES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(normalize(place)) + r"\b", norm):
            return place
    return None


# ---------------------------------------------------------------------------
# Simulations des outils IA
# ---------------------------------------------------------------------------
def demo_transcribe(audio_name: str) -> dict:
    name = normalize(audio_name or "")
    text = DEMO_TRANSCRIPTS["default"]
    for key, value in DEMO_TRANSCRIPTS.items():
        if key != "default" and key in name:
            text = value
            break
    return {
        "text": text,
        "language": "fra",
        "simulated": True,
        "note": "Transcription SIMULÉE (mode DEMO) : l'audio n'a pas été transcrit par Seamless M4T v2.",
    }


def demo_analyze_image(image_name: str, hint_text: str = "") -> dict:
    """Simulation : le contenu de la photo n'est PAS analysé. Le résultat dépend du nom du fichier."""
    name = normalize(image_name or "")
    if any(k in name for k in ("propre", "clean", "ok", "bon_etat")):
        assessment, summary = "no_problem_visible", "Scène visible, aucun problème apparent (simulation)."
    elif any(k in name for k in ("flou", "blur", "sombre", "dark")):
        assessment, summary = "unusable", "Photo trop floue ou trop sombre (simulation)."
    elif any(k in name for k in ("selfie", "capture", "screenshot", "interieur")):
        assessment, summary = "unrelated", "Photo sans lien apparent avec un problème urbain (simulation)."
    else:
        assessment = "problem_visible"
        cat, _ = classify_text(name + " " + (hint_text or ""))
        cat = cat or "waste"
        summary = f"{CATEGORY_LABELS[cat]} visible sur la voie publique (simulation)."
    cat_img, _ = classify_text(name + " " + (hint_text or "")) if assessment == "problem_visible" else (None, 0)
    if assessment == "problem_visible" and not cat_img:
        cat_img = "waste"
    danger = any(k in name for k in ("cable", "danger", "trou_profond"))
    return {
        "image_assessment": assessment,
        "summary": summary,
        "detected_category": cat_img,
        "immediate_danger": danger,
        "simulated": True,
        "note": "Résultat SIMULÉ (mode DEMO) : la photo n'a pas été analysée par Muse Glimmer 30B.",
    }


def demo_check_consistency(text_summary: str, image_category: str | None) -> dict:
    text_cat, _ = classify_text(text_summary)
    if not text_cat or not image_category:
        consistent = True
        explanation = "Comparaison limitée : une des deux sources ne permet pas de déterminer une catégorie."
    else:
        consistent = text_cat == image_category
        explanation = (
            "Le texte et la photo décrivent le même type de problème."
            if consistent
            else f"Le texte évoque « {CATEGORY_LABELS[text_cat]} » mais la photo « {CATEGORY_LABELS[image_category]} »."
        )
    return {"consistent": consistent, "explanation": explanation + " (simulation)", "simulated": True}


def demo_report_sheet(text: str, location: str | None, category_hint: str | None,
                      image_info: dict | None) -> dict:
    """Construit une fiche simulée à partir des données réellement fournies."""
    cat, hits = classify_text(text)
    if not cat:
        cat = (image_info or {}).get("detected_category") or category_hint or "other"
    severity = severity_from_text(text, cat)
    if (image_info or {}).get("immediate_danger"):
        severity = "critical"
    loc = location or "localisation non précisée"
    label = CATEGORY_LABELS[cat]
    title = f"{label} – {loc}" if location else label
    desc_parts = [f"Signalement citoyen concernant : {label.lower()}."]
    if location:
        desc_parts.append(f"Localisation déclarée : {location}.")
    if text:
        desc_parts.append(f"Éléments rapportés par le citoyen : « {text.strip()[:400]} »")
    if image_info and image_info.get("image_assessment") == "problem_visible":
        desc_parts.append("Une photographie accompagne le signalement.")
    confidence = 0.55 + min(hits, 3) * 0.1 if hits else 0.5
    if category_hint and category_hint == cat:
        confidence += 0.05
    return {
        "category": cat,
        "severity": severity,
        "title": title,
        "description": " ".join(desc_parts),
        "responsible_service": SERVICE_SUGGESTIONS[cat],
        "recommendation": RECOMMENDATIONS[cat],
        "confidence": round(min(confidence, 0.9), 2),
        "needs_human_review": False,
        "location": location,
        "immediate_danger": bool((image_info or {}).get("immediate_danger")),
    }
