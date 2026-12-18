"""
Agent de qualification SUNU ALERT.

Mode REAL : Muse Glimmer 30B (Meta) choisit lui-même les outils via son appel
d'outils natif. Django exécute les outils demandés, renvoie les résultats, trace
chaque étape et applique les limites (6 appels d'outils, 90 s).

Mode DEMO : la décision des outils est simulée de façon déterministe selon les
contenus fournis. Chaque étape porte "mode": "demo".
"""
import json
import logging
import time

from django.conf import settings

from reports.models import TranscriptionStatus

from . import demo_service as demo
from .muse_service import AGENT_SYSTEM_PROMPT, MuseService
from .seamless_service import AIConfigurationError, AIServiceError, SeamlessService
from .tools import (QUESTION_LOCATION, TOOL_FUNCTIONS, TOOL_NAMES, TOOL_SCHEMAS, usable_text)
from .validators import extract_json

logger = logging.getLogger("reports")


class AgentContext:
    def __init__(self, report, mode):
        self.report = report
        self.mode = mode
        self.seamless = SeamlessService() if mode == "real" else None
        self.muse = MuseService() if mode == "real" else None
        self.had_errors = False
        self.partial = False
        self.awaiting_clarification = False
        self.sheet_generated = False
        self.iterations = 0
        self.started = time.monotonic()
        self.flags = set()  # étapes déjà décidées par le planificateur DEMO

    @property
    def elapsed(self):
        return time.monotonic() - self.started

    def remaining(self):
        return settings.AGENT_GLOBAL_TIMEOUT - self.elapsed


def _append_trace(ctx, tool, reason, result, duration_ms):
    trace = list(ctx.report.agent_trace or [])
    trace.append({
        "step": len(trace) + 1,
        "tool": tool,
        "reason": (reason or "")[:300],
        "status": result["status"],
        "duration_ms": duration_ms,
        "output_summary": (result.get("summary") or "")[:400],
        "mode": ctx.mode,
    })
    ctx.report.agent_trace = trace


def execute_tool(ctx, name, args, reason=""):
    if name not in TOOL_NAMES:
        result = {"status": "refused", "summary": f"Outil inconnu : {name}", "data": {}, "stop": False}
        _append_trace(ctx, name or "?", reason, result, 0)
        return result
    start = time.monotonic()
    try:
        result = TOOL_FUNCTIONS[name](ctx, args or {})
    except Exception as exc:  # un outil ne doit jamais faire tomber le pipeline
        logger.exception("Erreur outil %s", name)
        ctx.had_errors = True
        result = {"status": "error", "summary": f"Erreur interne : {exc.__class__.__name__}", "data": {}, "stop": False}
    ctx.iterations += 1
    _append_trace(ctx, name, reason or args.get("reason", ""), result, int((time.monotonic() - start) * 1000))
    return result


# ---------------------------------------------------------------------------
# Planificateur DEMO (déterministe)
# ---------------------------------------------------------------------------
def _demo_next_action(ctx):
    r = ctx.report
    analysis = r.ai_analysis or {}
    rid = str(r.pk)

    if r.audio and r.transcription_status == TranscriptionStatus.NOT_APPLICABLE:
        return "transcribe_audio", {"report_id": rid}, "Un message vocal est fourni"

    if r.image and not r.image_assessment and "image" not in ctx.flags:
        ctx.flags.add("image")
        hint, _ = demo.classify_text(usable_text(r))
        q = {
            "waste": "Y a-t-il des déchets sur la voie publique ?",
            "flooding": "La zone est-elle inondée ?",
            "infrastructure": "La route ou l'infrastructure est-elle endommagée ?",
            "lighting": "Un équipement d'éclairage est-il visible et endommagé ?",
        }.get(hint, "Quel problème urbain est visible sur cette photo ?")
        return "analyze_image", {"report_id": rid, "question": q}, "Une photo est fournie : vérifier le problème visible"

    text = usable_text(r)
    if (r.image_assessment == "problem_visible" and text and "consistency" not in analysis
            and "consistency" not in ctx.flags):
        ctx.flags.add("consistency")
        img = analysis.get("image") or {}
        return "check_consistency", {"text_summary": text[:500], "image_summary": img.get("summary", "")}, \
            "Texte et photo disponibles : vérifier qu'ils concordent"

    has_content = bool(text) or r.image_assessment == "problem_visible"
    location = r.location or demo.extract_place(text)
    if not has_content:
        # generate_report_sheet appliquera le garde-fou et posera la bonne question
        return "generate_report_sheet", {"data": {}}, "Aucun contenu exploitable : tentative de conclusion"

    if not location and not r.clarification_question:
        return "request_clarification", {"question": QUESTION_LOCATION, "kind": "location"}, \
            "La localisation manque et n'apparaît ni dans le texte ni dans la transcription"

    category, _ = demo.classify_text(text)
    category = category or (analysis.get("image") or {}).get("detected_category") or r.category_selected or "other"

    if location and "similar" not in ctx.flags:
        ctx.flags.add("similar")
        return "find_similar_reports", {"category": category, "location": location}, \
            f"Vérifier l'existence d'un signalement similaire à {location}"

    sheet = demo.demo_report_sheet(text, location, r.category_selected, analysis.get("image"))
    return "generate_report_sheet", {"data": sheet}, "Toutes les informations utiles sont réunies"


def _run_demo(ctx):
    while ctx.iterations < settings.AGENT_MAX_ITERATIONS:
        name, args, reason = _demo_next_action(ctx)
        result = execute_tool(ctx, name, args, reason)
        if result.get("stop"):
            return
    ctx.partial = True


# ---------------------------------------------------------------------------
# Boucle REAL (Muse Glimmer 30B choisit les outils)
# ---------------------------------------------------------------------------
def _initial_context(report):
    analysis = report.ai_analysis or {}
    ctx = {
        "report_id": str(report.pk),
        "contenus_fournis": {
            "texte": bool(report.description_originale),
            "image": bool(report.image),
            "audio": bool(report.audio),
        },
        "texte_citoyen": report.description_originale or None,
        "langue_audio_declaree": report.audio_language,
        "localisation_declaree": report.location or None,
        "categorie_choisie": report.category_selected,
    }
    # Reprise après clarification : on fournit ce qui est déjà connu
    if report.transcription_status != TranscriptionStatus.NOT_APPLICABLE:
        ctx["transcription"] = {"statut": report.transcription_status, "texte": report.transcription}
    if analysis.get("image"):
        ctx["analyse_image_deja_faite"] = analysis["image"]
    if report.clarification_question:
        ctx["question_posee"] = report.clarification_question
        ctx["reponse_citoyen"] = report.clarification_answer
        ctx["note"] = "Une question a déjà été posée : tu ne peux plus en poser. Conclus avec generate_report_sheet."
    return "Nouveau signalement à qualifier :\n" + json.dumps(ctx, ensure_ascii=False, indent=2)


def _run_real(ctx):
    report = ctx.report
    messages = [
        {"role": "system", "content": AGENT_SYSTEM_PROMPT},
        {"role": "user", "content": _initial_context(report)},
    ]
    nudged = False
    while ctx.iterations < settings.AGENT_MAX_ITERATIONS:
        if ctx.remaining() <= 1:
            _append_trace(ctx, "muse_agent", "Limite de temps", {"status": "error",
                          "summary": f"Délai global de {settings.AGENT_GLOBAL_TIMEOUT} s atteint"}, 0)
            break
        start = time.monotonic()
        try:
            reply = ctx.muse.chat(messages, tools=TOOL_SCHEMAS,
                                  timeout=max(1, min(settings.AI_REQUEST_TIMEOUT, int(ctx.remaining()))))
        except (AIConfigurationError, AIServiceError) as exc:
            ctx.had_errors = True
            _append_trace(ctx, "muse_agent", "Décision de l'agent", {"status": "error", "summary": str(exc)},
                          int((time.monotonic() - start) * 1000))
            report.ai_error = str(exc)
            break

        calls = reply.get("tool_calls") or []
        if not calls:
            # Muse a répondu sans outil : on tente d'interpréter une fiche JSON
            try:
                data = extract_json(reply.get("content") or "")
                calls = [{"id": "final", "name": "generate_report_sheet", "arguments": {"data": data}}]
            except ValueError:
                if nudged:
                    break
                nudged = True
                messages.append({"role": "assistant", "content": reply.get("content") or ""})
                messages.append({"role": "user", "content": "Appelle maintenant un outil, ou generate_report_sheet pour conclure."})
                continue

        messages.append(reply.get("raw_message") or {"role": "assistant", "content": reply.get("content")})
        for call in calls:
            args = call.get("arguments") or {}
            result = execute_tool(ctx, call.get("name"), args, args.get("reason", ""))
            messages.append({
                "role": "tool", "tool_call_id": call.get("id"),
                "content": json.dumps({"status": result["status"], "summary": result["summary"],
                                       "data": result.get("data")}, ensure_ascii=False, default=str)[:6000],
            })
            if result.get("stop"):
                return
            if ctx.iterations >= settings.AGENT_MAX_ITERATIONS:
                break

    # L'agent n'a pas conclu : fiche partielle
    ctx.partial = True
    report.add_review_reason("L'agent n'a pas conclu dans les limites (6 outils / 90 s) : fiche partielle")
    if not ctx.sheet_generated and (usable_text(report) or report.image_assessment == "problem_visible"):
        start = time.monotonic()
        try:
            sheet = ctx.muse.analyze_report(usable_text(report), report.image if report.image_assessment == "problem_visible" else None,
                                            report.location, report.category_selected)
            # passage par l'outil pour appliquer les mêmes garde-fous
            execute_tool(ctx, "generate_report_sheet", {"data": sheet}, "Fiche partielle après limite atteinte")
        except (AIConfigurationError, AIServiceError, ValueError) as exc:
            _append_trace(ctx, "muse_agent", "Fiche partielle", {"status": "error", "summary": str(exc)},
                          int((time.monotonic() - start) * 1000))


def run_agent(report):
    mode = settings.AI_MODE if settings.AI_MODE in ("demo", "real") else "demo"
    ctx = AgentContext(report, mode)
    report.ai_mode = mode
    if mode == "real":
        try:
            ctx.muse.check_configuration()
        except AIConfigurationError as exc:
            report.ai_error = str(exc)
            _append_trace(ctx, "muse_agent", "Vérification de la configuration",
                          {"status": "error", "summary": str(exc)}, 0)
            report.add_review_reason("Erreur de configuration IA : dossier à qualifier manuellement")
            return "failed", ctx
        _run_real(ctx)
    else:
        _run_demo(ctx)

    report.agent_iterations = (report.agent_iterations or 0) + ctx.iterations
    if ctx.awaiting_clarification:
        return "awaiting_clarification", ctx
    if ctx.sheet_generated:
        return ("partial" if (ctx.had_errors or ctx.partial) else "completed"), ctx
    return ("partial" if ctx.iterations else "failed"), ctx
