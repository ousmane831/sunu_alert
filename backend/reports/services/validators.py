"""
Validation des fichiers téléversés et des réponses JSON produites par l'IA.
Aucune réponse de l'IA n'est acceptée sans passer par ces contrôles.
"""
import json
import re

from django.conf import settings
from PIL import Image, UnidentifiedImageError

from reports.models import Category, Severity

IMAGE_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
AUDIO_EXTENSIONS = {"wav", "mp3", "m4a", "webm", "ogg"}

SUGGESTION_SUFFIX = " (suggestion à confirmer)"


class FileValidationError(ValueError):
    pass


def validate_image_file(f):
    max_bytes = settings.MAX_IMAGE_MB * 1024 * 1024
    if f.size > max_bytes:
        raise FileValidationError(f"L'image dépasse la taille maximale de {settings.MAX_IMAGE_MB} Mo.")
    try:
        pos = f.tell()
        img = Image.open(f)
        fmt = img.format
        img.verify()  # vérifie le contenu réel, pas seulement l'extension
        f.seek(pos)
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise FileValidationError("Le fichier image est invalide ou corrompu.")
    if fmt not in IMAGE_FORMATS:
        raise FileValidationError("Format d'image non accepté. Formats acceptés : JPEG, PNG, WebP.")
    return fmt


def _sniff_audio(head: bytes) -> str | None:
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "mp3"
    if head[4:8] == b"ftyp":
        return "m4a"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if head[:4] == b"OggS":
        return "ogg"
    return None


def validate_audio_file(f):
    max_bytes = settings.MAX_AUDIO_MB * 1024 * 1024
    if f.size > max_bytes:
        raise FileValidationError(f"Le fichier audio dépasse la taille maximale de {settings.MAX_AUDIO_MB} Mo.")
    name = (getattr(f, "name", "") or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    pos = f.tell()
    head = f.read(16)
    f.seek(pos)
    kind = _sniff_audio(head)
    if ext not in AUDIO_EXTENSIONS or kind is None:
        raise FileValidationError("Format audio non accepté. Formats acceptés : WAV, MP3, M4A, WebM.")
    return kind


# ---------------------------------------------------------------------------
# Extraction et validation du JSON produit par Muse
# ---------------------------------------------------------------------------
def extract_json(text: str):
    """Extrait le premier objet JSON d'une réponse texte du modèle."""
    if isinstance(text, dict):
        return text
    if not text:
        raise ValueError("Réponse vide du modèle.")
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidate = fenced.group(1) if fenced else None
    if candidate is None:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Aucun objet JSON trouvé dans la réponse du modèle.")
        candidate = text[start : end + 1]
    return json.loads(candidate)


def _clean_str(value, max_len):
    if value is None:
        return None
    value = str(value).strip()
    return value[:max_len] if value else None


def validate_report_sheet(data: dict) -> dict:
    """Valide et normalise la fiche produite par l'agent. Lève ValueError si inexploitable."""
    if not isinstance(data, dict):
        raise ValueError("La fiche doit être un objet JSON.")

    category = str(data.get("category") or "").strip().lower()
    if category not in Category.values:
        category = Category.OTHER

    severity = str(data.get("severity") or "").strip().lower()
    if severity not in Severity.values:
        severity = Severity.MEDIUM

    title = _clean_str(data.get("title"), 255)
    description = _clean_str(data.get("description"), 5000)
    if not title or not description:
        raise ValueError("La fiche doit contenir au minimum un titre et une description.")

    service = _clean_str(data.get("responsible_service"), 200)
    if service and "confirmer" not in service.lower():
        service = service + SUGGESTION_SUFFIX

    try:
        confidence = float(data.get("confidence"))
        confidence = max(0.0, min(1.0, confidence))
    except (TypeError, ValueError):
        confidence = None

    return {
        "category": category,
        "severity": severity,
        "title": title,
        "description": description,
        "responsible_service": service,
        "recommendation": _clean_str(data.get("recommendation"), 2000),
        "confidence": confidence,
        "needs_human_review": bool(data.get("needs_human_review", False)),
        "location": _clean_str(data.get("location"), 255),
        "immediate_danger": bool(data.get("immediate_danger", False)),
    }
