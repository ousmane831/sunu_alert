"""
Outils de l'agent de qualification.

Seuls deux moteurs d'IA sont utilisés, tous deux de Meta :
  - transcribe_audio  -> Seamless M4T v2
  - analyze_image, check_consistency -> Muse Glimmer 30B
Les autres outils sont des fonctions Django déterministes (PostgreSQL, validation).

Chaque outil retourne un dict :
  {"status": "success|skipped|refused|error", "summary": str, "data": dict, "stop": bool}
"""
import re
from datetime import timedelta

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.utils import timezone

from reports.models import KnowledgeEntry, Report, TranscriptionStatus

from . import demo_service as demo
from .seamless_service import AIConfigurationError, AIServiceError
from .validators import validate_report_sheet

REASON_PARAM = {"type": "string", "description": "Pourquoi tu appelles cet outil (une phrase, en français)."}

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "transcribe_audio",
        "description": "Transcrit le message vocal du citoyen avec Seamless M4T v2 (Meta). Uniquement si un audio est fourni.",
        "parameters": {"type": "object", "properties": {
            "report_id": {"type": "string"}, "reason": REASON_PARAM}, "required": ["report_id"]}}},
    {"type": "function", "function": {
        "name": "analyze_image",
        "description": "Pose une question précise sur la photo du signalement (vision Muse). Uniquement si une image est fournie.",
        "parameters": {"type": "object", "properties": {
            "report_id": {"type": "string"},
            "question": {"type": "string", "description": "Ex. « Y a-t-il des déchets sur la voie publique ? »"},
            "reason": REASON_PARAM}, "required": ["report_id", "question"]}}},
    {"type": "function", "function": {
        "name": "find_similar_reports",
        "description": "Cherche dans la base les signalements de même catégorie et même localisation des 7 derniers jours.",
        "parameters": {"type": "object", "properties": {
            "category": {"type": "string", "enum": ["waste", "infrastructure", "flooding", "lighting", "other"]},
            "location": {"type": "string"}, "reason": REASON_PARAM}, "required": ["category", "location"]}}},
    {"type": "function", "function": {
        "name": "search_knowledge",
        "description": "Recherche dans les références institutionnelles vérifiées pour étayer une recommandation ou une compétence de service. Les résultats incluent leur source et leurs limites.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Question ou mots-clés sur le problème et le service recherché."},
            "reason": REASON_PARAM}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "check_consistency",
        "description": "Compare le texte (ou la transcription) et l'analyse de la photo, et signale une incohérence.",
        "parameters": {"type": "object", "properties": {
            "text_summary": {"type": "string"}, "image_summary": {"type": "string"}, "reason": REASON_PARAM},
            "required": ["text_summary", "image_summary"]}}},
    {"type": "function", "function": {
        "name": "request_clarification",
        "description": "Pose UNE question au citoyen quand une information indispensable manque (localisation, contenu illisible). Une seule fois par signalement.",
        "parameters": {"type": "object", "properties": {
            "question": {"type": "string"},
            "kind": {"type": "string", "enum": ["location", "content"]}, "reason": REASON_PARAM},
            "required": ["question"]}}},
    {"type": "function", "function": {
        "name": "generate_report_sheet",
        "description": "Produit la fiche finale. Termine le travail de l'agent.",
        "parameters": {"type": "object", "properties": {
            "data": {"type": "object", "properties": {
                "category": {"type": "string", "enum": ["waste", "infrastructure", "flooding", "lighting", "other"]},
                "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                "title": {"type": "string"}, "description": {"type": "string"},
                "responsible_service": {"type": "string", "description": "Suggestion à confirmer"},
                "recommendation": {"type": "string"},
                "confidence": {"type": "number"}, "needs_human_review": {"type": "boolean"},
                "location": {"type": "string"}, "immediate_danger": {"type": "boolean"}},
                "required": ["category", "severity", "title", "description"]},
            "reason": REASON_PARAM}, "required": ["data"]}}},
]

TOOL_NAMES = {t["function"]["name"] for t in TOOL_SCHEMAS}

QUESTION_LOCATION = "Où se trouve exactement ce problème (quartier, commune, repère proche) ?"
QUESTION_NO_PROBLEM = "Nous ne voyons pas de problème sur la photo. Pouvez-vous décrire ce que vous souhaitez signaler ?"
QUESTION_UNUSABLE = "La photo est difficile à exploiter. Pouvez-vous décrire le problème en quelques mots ?"
QUESTION_AUDIO = ("Votre message vocal n'a pas pu être transcrit automatiquement. Pouvez-vous ajouter une photo "
                  "ou une courte description écrite (en français ou en wolof) ?")
QUESTION_EMPTY = "Pouvez-vous décrire en quelques mots le problème que vous souhaitez signaler ?"

WOLOF_MARKERS = ["dafa", "dafay", "am na", "amna", "ndax", "mbalit", "lool", "nekk", "fii", "fi ", " yi ",
                 " bi ", " ci ", "waaw", "deedeet", "jamm", "nit ñi", "nit ni", "dund", "yàgg", "yagg", "ñu ", "nu ngi"]


# ---------------------------------------------------------------------------
# Aides
# ---------------------------------------------------------------------------
def usable_text(report: Report) -> str:
    """Texte exploitable : description écrite + transcription fiable + précision de contenu."""
    parts = []
    if report.description_originale:
        parts.append(report.description_originale.strip())
    if report.transcription and report.transcription_status == TranscriptionStatus.SUCCESS:
        parts.append(report.transcription.strip())
    analysis = report.ai_analysis or {}
    if report.clarification_answer and analysis.get("clarification_kind") == "content":
        parts.append(report.clarification_answer.strip())
    return " ".join(p for p in parts if p)


def looks_like_wolof(text: str) -> bool:
    norm = " " + (text or "").lower() + " "
    return sum(1 for m in WOLOF_MARKERS if m in norm) >= 2


def transcription_suspicious(text: str) -> str | None:
    words = re.findall(r"\w+", text or "", re.UNICODE)
    if len(words) < 3:
        return "transcription vide ou trop courte"
    if len(words) >= 8 and len(set(w.lower() for w in words)) / len(words) < 0.4:
        return "répétitions anormales"
    return None


def _result(status, summary, data=None, stop=False):
    return {"status": status, "summary": summary, "data": data or {}, "stop": stop}


def _analysis(report):
    if report.ai_analysis is None:
        report.ai_analysis = {}
    return report.ai_analysis


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
def transcribe_audio(ctx, args):
    report = ctx.report
    if not report.audio:
        return _result("refused", "Aucun message vocal n'est fourni.")
    if report.transcription_status != TranscriptionStatus.NOT_APPLICABLE:
        return _result("skipped", f"Déjà traité ({report.get_transcription_status_display()}).")

    lang = report.audio_language or "fr"
    if lang in ("wo", "other"):
        report.transcription_status = TranscriptionStatus.UNSUPPORTED_LANGUAGE
        label = "le wolof" if lang == "wo" else "cette langue"
        report.add_review_reason(
            "Audio à écouter par un agent parlant wolof" if lang == "wo"
            else "Audio à écouter par un agent parlant la langue du citoyen"
        )
        return _result("skipped", f"Transcription non tentée : {label} n'est pas pris en charge par Seamless M4T v2.")

    try:
        if ctx.mode == "demo":
            out = demo.demo_transcribe(report.audio.name)
            name = (report.audio.name or "").lower()
            if "bruit" in name or "noise" in name:
                out["text"] = "euh euh euh euh euh euh euh euh euh"
        else:
            out = ctx.seamless.transcribe_audio(report.audio, source_language="fr")
    except (AIConfigurationError, AIServiceError, ValueError) as exc:
        report.transcription_status = TranscriptionStatus.FAILED
        report.add_review_reason("Échec de la transcription : audio à écouter par un agent")
        ctx.had_errors = True
        return _result("error", str(exc))

    text = out.get("text", "")
    report.transcription = text
    _analysis(report)["transcription_meta"] = {k: v for k, v in out.items() if k != "text"}

    suspicious = transcription_suspicious(text)
    reliable = suspicious is None
    if suspicious and ctx.mode == "real":
        try:
            verdict = ctx.muse.assess_transcription(text)
            reliable = verdict["reliable"]
            suspicious = verdict.get("reason") or suspicious
        except (AIConfigurationError, AIServiceError, ValueError) as exc:
            ctx.had_errors = True
            suspicious = f"{suspicious} (évaluation Muse impossible : {exc})"
            reliable = False
    if not reliable:
        report.transcription_status = TranscriptionStatus.UNRELIABLE
        report.add_review_reason("Transcription jugée non fiable : audio à écouter par un agent")
        return _result("success", f"Transcription obtenue mais NON FIABLE ({suspicious}).")

    report.transcription_status = TranscriptionStatus.SUCCESS
    n = len(text.split())
    return _result("success", f"Transcription FR, {n} mots" + (" (simulée)" if ctx.mode == "demo" else ""))


def analyze_image(ctx, args):
    report = ctx.report
    if not report.image:
        return _result("refused", "Aucune photo n'est fournie.")
    analysis = _analysis(report)
    if report.image_assessment and "image" in analysis:
        return _result("skipped", "Photo déjà analysée.", analysis["image"])
    question = (args.get("question") or "Quel problème urbain est visible sur cette photo ?")[:300]
    try:
        if ctx.mode == "demo":
            out = demo.demo_analyze_image(report.image.name, report.description_originale)
        else:
            out = ctx.muse.analyze_image(report.image, question)
    except (AIConfigurationError, AIServiceError, ValueError) as exc:
        ctx.had_errors = True
        report.add_review_reason("Analyse de la photo impossible : photo à vérifier par un agent")
        analysis["image_error"] = str(exc)
        return _result("error", str(exc))
    out["question"] = question
    analysis["image"] = out
    report.image_assessment = out["image_assessment"]
    if out["image_assessment"] == "unrelated":
        report.add_review_reason("Photo sans lien apparent avec un problème urbain (ignorée pour l'analyse)")
    return _result("success", out.get("summary") or out["image_assessment"], out)


def find_similar_reports(ctx, args):
    report = ctx.report
    category = args.get("category") or "other"
    location = (args.get("location") or "").strip()
    if not location:
        return _result("skipped", "Pas de localisation : recherche de doublons impossible.")
    since = timezone.now() - timedelta(days=7)
    qs = (Report.objects.filter(created_at__gte=since, location__icontains=location[:60])
          .exclude(pk=report.pk)
          .filter(models_q_category(category))
          .exclude(report_status="rejected")
          .order_by("-created_at"))
    found = list(qs.values("id", "reference", "created_at")[:5])
    similar = [{"id": str(r["id"]), "reference": r["reference"], "created_at": r["created_at"].isoformat()} for r in found]
    _analysis(report)["similar_reports"] = similar
    if similar:
        report.possible_duplicate_of_id = similar[0]["id"]
        report.add_review_reason(f"Doublon possible de {similar[0]['reference']} (décision de l'administrateur)")
        return _result("success", f"{len(similar)} signalement(s) similaire(s) : {similar[0]['reference']}", {"similar": similar})
    return _result("success", "Aucun signalement similaire sur 7 jours.", {"similar": []})


def search_knowledge(ctx, args):
    query_text = " ".join((args.get("query") or "").split())[:300]
    if len(query_text) < 3:
        return _result("refused", "La recherche documentaire nécessite une question ou des mots-clés.")

    terms = re.findall(r"[^\W_]+", query_text, flags=re.UNICODE)
    if not terms:
        return _result("refused", "La recherche documentaire ne contient aucun terme exploitable.")
    query = SearchQuery(terms[0], config="french")
    for term in terms[1:12]:
        query |= SearchQuery(term, config="french")
    vector = (
        SearchVector("title", weight="A", config="french")
        + SearchVector("content", weight="B", config="french")
        + SearchVector("territory", weight="C", config="french")
    )
    entries = list(
        KnowledgeEntry.objects.filter(is_active=True)
        .annotate(rank=SearchRank(vector, query))
        .filter(rank__gt=0)
        .order_by("-rank", "title")[:3]
    )
    if not entries:
        return _result(
            "skipped",
            "Aucune référence vérifiée ne correspond. Ne pas attribuer de compétence officielle sans source.",
        )

    results = []
    analysis = dict(ctx.report.ai_analysis or {})
    references = list(analysis.get("knowledge_references") or [])
    known_ids = {ref.get("entry_id") for ref in references}
    for entry in entries:
        reference = {
            "entry_id": entry.pk,
            "title": entry.title,
            "source_name": entry.source_name,
            "source_url": entry.source_url,
            "territory": entry.territory,
            "last_verified_at": entry.last_verified_at.isoformat(),
        }
        results.append({**reference, "excerpt": entry.content[:1400]})
        if entry.pk not in known_ids:
            references.append(reference)
            known_ids.add(entry.pk)

    analysis["knowledge_references"] = references[:10]
    ctx.report.ai_analysis = analysis
    return _result(
        "success",
        f"{len(results)} référence(s) vérifiée(s) trouvée(s). Respecter leur périmètre et leurs limites.",
        {"results": results},
    )


def models_q_category(category):
    from django.db.models import Q
    return Q(detected_category=category) | Q(detected_category__isnull=True, category_selected=category)


def check_consistency(ctx, args):
    report = ctx.report
    text_summary = (args.get("text_summary") or usable_text(report))[:1500]
    image_info = (report.ai_analysis or {}).get("image") or {}
    image_summary = (args.get("image_summary") or image_info.get("summary") or "")[:1500]
    if not text_summary or not image_summary:
        return _result("skipped", "Comparaison impossible : texte ou analyse de photo manquant.")
    try:
        if ctx.mode == "demo":
            out = demo.demo_check_consistency(text_summary, image_info.get("detected_category"))
        else:
            out = ctx.muse.check_consistency(text_summary, image_summary)
    except (AIConfigurationError, AIServiceError, ValueError) as exc:
        ctx.had_errors = True
        return _result("error", str(exc))
    _analysis(report)["consistency"] = out
    if not out["consistent"]:
        report.add_review_reason("Incohérence entre le texte et la photo")
        return _result("success", "Incohérence détectée : " + out["explanation"], out)
    return _result("success", "Le texte et la photo concordent.", out)


def request_clarification(ctx, args):
    report = ctx.report
    if report.clarification_question:
        return _result("refused", "Une question a déjà été posée pour ce signalement : il faut conclure avec les données disponibles.")
    question = (args.get("question") or QUESTION_EMPTY).strip()[:500]
    kind = args.get("kind") if args.get("kind") in ("location", "content") else (
        "location" if "où" in question.lower() or "localisation" in question.lower() else "content")
    report.clarification_question = question
    _analysis(report)["clarification_kind"] = kind
    report.add_review_reason("Précision demandée au citoyen (sans réponse pour l'instant)")
    ctx.awaiting_clarification = True
    return _result("success", f"Question posée au citoyen : « {question} »", {"kind": kind}, stop=True)


def generate_report_sheet(ctx, args):
    """Valide la fiche proposée par l'agent et applique les garde-fous déterministes."""
    report = ctx.report
    analysis = _analysis(report)
    text = usable_text(report)
    image_info = analysis.get("image") or {}
    assessment = report.image_assessment

    # Garde-fou 1 : aucune fiche inventée sans contenu exploitable
    if not text and assessment != "problem_visible":
        if not report.clarification_question:
            if assessment == "no_problem_visible":
                q = QUESTION_NO_PROBLEM
            elif assessment in ("unusable", "unrelated"):
                q = QUESTION_UNUSABLE
            elif report.audio and report.transcription_status != TranscriptionStatus.SUCCESS:
                q = QUESTION_AUDIO
            else:
                q = QUESTION_EMPTY
            res = request_clarification(ctx, {"question": q, "kind": "content"})
            res["summary"] = "Fiche refusée par le garde-fou (aucun contenu exploitable). " + res["summary"]
            return res
        report.add_review_reason("Aucun contenu exploitable : dossier à qualifier manuellement")
        ctx.partial = True
        return _result("refused", "Aucun contenu exploitable : pas de fiche générée.", stop=True)

    try:
        sheet = validate_report_sheet(args.get("data") or {})
    except ValueError as exc:
        ctx.had_errors = True
        return _result("error", f"Fiche invalide : {exc}")

    # Garde-fou 2 : la localisation n'est jamais inventée
    location = report.location.strip() if report.location else None
    if not location and sheet.get("location"):
        if sheet["location"].lower() in text.lower():
            location = sheet["location"]
            report.location = location
    if not location:
        if not report.clarification_question:
            res = request_clarification(ctx, {"question": QUESTION_LOCATION, "kind": "location"})
            res["summary"] = "Localisation absente. " + res["summary"]
            return res
        report.add_review_reason("Localisation non précisée")
    sheet["location"] = location

    # Garde-fou 3 : revue humaine
    if looks_like_wolof(report.description_originale) or looks_like_wolof(report.clarification_answer or ""):
        analysis["language_unverified"] = True
        sheet["confidence"] = min(sheet["confidence"] if sheet["confidence"] is not None else 0.5, 0.5)
        report.add_review_reason("Texte possiblement en wolof : langue non vérifiée")
    if sheet["confidence"] is None or sheet["confidence"] < 0.6:
        report.add_review_reason("Confiance de l'analyse inférieure à 0,6")
    if assessment == "no_problem_visible":
        report.add_review_reason("Aucun problème visible sur la photo alors que le texte en décrit un")
    if assessment == "unusable":
        report.add_review_reason("Photo inexploitable")
    if sheet["immediate_danger"] or image_info.get("immediate_danger"):
        sheet["severity"] = "critical"
        sheet["immediate_danger"] = True
        report.add_review_reason("Danger immédiat possible : priorité critique proposée, à valider par un humain")
    if sheet["needs_human_review"]:
        report.add_review_reason("Revue humaine demandée par l'agent")
    if ctx.had_errors:
        report.add_review_reason("Analyse partielle : un outil IA a échoué")

    report.detected_category = sheet["category"]
    report.title_generated = sheet["title"]
    report.description_generated = sheet["description"]
    report.severity = sheet["severity"]
    report.responsible_service = sheet["responsible_service"]
    report.recommendation = sheet["recommendation"]
    report.confidence = sheet["confidence"]
    analysis["sheet"] = sheet
    analysis["immediate_danger"] = sheet["immediate_danger"]
    ctx.sheet_generated = True
    return _result("success", f"Fiche générée : {sheet['category']}, priorité {sheet['severity']}", {"sheet": sheet}, stop=True)


TOOL_FUNCTIONS = {
    "transcribe_audio": transcribe_audio,
    "analyze_image": analyze_image,
    "find_similar_reports": find_similar_reports,
    "search_knowledge": search_knowledge,
    "check_consistency": check_consistency,
    "request_clarification": request_clarification,
    "generate_report_sheet": generate_report_sheet,
}
