"""
Pipeline de traitement : délègue entièrement la qualification à l'agent.
Exécution synchrone (pas de Celery/Redis pour le MVP).
Une erreur n'efface jamais les données originales du citoyen.
"""
import logging

from reports.models import ProcessingStatus

from .agent import run_agent

logger = logging.getLogger("reports")

PENDING_REASON = "Précision demandée au citoyen (sans réponse pour l'instant)"


def process_report(report):
    report.processing_status = ProcessingStatus.PROCESSING
    report.save(update_fields=["processing_status", "updated_at"])
    try:
        status, _ = run_agent(report)
    except Exception as exc:  # filet de sécurité : le dossier est conservé
        logger.exception("Échec du pipeline pour %s", report.reference)
        report.ai_error = f"Erreur interne du pipeline : {exc.__class__.__name__}"
        report.add_review_reason("Erreur interne pendant l'analyse : dossier à qualifier manuellement")
        status = ProcessingStatus.FAILED
    if status == ProcessingStatus.FAILED:
        report.add_review_reason("Analyse IA non réalisée")
    report.processing_status = status
    report.save()
    return report


def resume_with_clarification(report, answer: str):
    """Le citoyen a répondu à la question : l'agent reprend là où il s'était arrêté."""
    answer = answer.strip()[:1000]
    report.clarification_answer = answer
    kind = (report.ai_analysis or {}).get("clarification_kind")
    if kind == "location" and not report.location:
        report.location = answer[:255]  # réponse du citoyen, pas une invention
    reasons = [r for r in (report.review_reasons or []) if r != PENDING_REASON]
    report.review_reasons = reasons
    report.needs_human_review = bool(reasons)
    return process_report(report)
