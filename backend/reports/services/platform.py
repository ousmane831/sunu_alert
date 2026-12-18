"""
Accès à la plateforme d'IA des organisateurs (API compatible OpenAI, tous les modèles
derrière une seule URL de base). Seuls les modèles Meta (Seamless M4T v2, Muse Glimmer 30B)
sont sélectionnés. La clé n'est jamais journalisée ni renvoyée au frontend.
"""
import logging
import time

import requests
from django.conf import settings

logger = logging.getLogger("reports")

ROLE_KEYWORDS = {
    "muse": ("glimmer", "muse"),
    "seamless": ("seamless", "m4t"),
}
ROLE_LABEL = {"muse": "Muse Glimmer 30B", "seamless": "Seamless M4T v2"}

_models_cache = {"at": 0.0, "ids": None, "base": None}


class AIConfigurationError(RuntimeError):
    """Configuration manquante : jamais de substitut ni de résultat simulé en mode réel."""


class AIServiceError(RuntimeError):
    pass


def headers(json_body=True):
    h = {"Authorization": f"Bearer {settings.AI_PLATFORM_API_KEY}"}
    if json_body:
        h["Content-Type"] = "application/json"
    return h


def endpoint(explicit_url, path):
    if explicit_url:
        return explicit_url
    if not settings.AI_BASE_URL:
        return ""
    return settings.AI_BASE_URL + path


def _error_detail(response):
    """Extrait un message d'erreur court du serveur (sans données sensibles)."""
    try:
        data = response.json()
        msg = data.get("message") or data.get("detail") or (data.get("error") or {}).get("message") or data.get("error")
        return str(msg)[:240] if msg else ""
    except ValueError:
        return (response.text or "")[:240]


def raise_for_status(response, label):
    if response.status_code >= 400:
        detail = _error_detail(response)
        raise AIServiceError(f"{label} a répondu HTTP {response.status_code}" + (f" : {detail}" if detail else "."))


def list_models(force=False):
    """GET {AI_BASE_URL}/models — mis en cache 5 minutes."""
    if not settings.AI_BASE_URL or not settings.AI_PLATFORM_API_KEY:
        raise AIConfigurationError("AI_BASE_URL et AI_PLATFORM_API_KEY doivent être renseignés.")
    now = time.monotonic()
    if (not force and _models_cache["ids"] is not None and _models_cache["base"] == settings.AI_BASE_URL
            and now - _models_cache["at"] < 300):
        return _models_cache["ids"]
    try:
        r = requests.get(settings.AI_BASE_URL + "/models", headers=headers(False), timeout=15,
                         verify=settings.AI_VERIFY_SSL)
    except requests.RequestException as exc:
        raise AIServiceError(f"Plateforme IA injoignable ({exc.__class__.__name__}).")
    raise_for_status(r, "La plateforme IA (/models)")
    try:
        ids = [m["id"] for m in r.json().get("data", [])]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise AIServiceError("Liste des modèles illisible.")
    _models_cache.update(at=now, ids=ids, base=settings.AI_BASE_URL)
    return ids


def resolve_model(role):
    """Identifiant du modèle pour un rôle ("muse" ou "seamless"). Jamais de substitut d'un autre fournisseur."""
    explicit = settings.MUSE_MODEL_ID if role == "muse" else settings.SEAMLESS_MODEL_ID
    if explicit:
        return explicit
    ids = list_models()
    matches = [i for i in ids if any(k in i.lower() for k in ROLE_KEYWORDS[role])]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise AIConfigurationError(
            f"{ROLE_LABEL[role]} introuvable sur la plateforme (modèles disponibles : {', '.join(ids) or 'aucun'}). "
            f"Renseignez {'MUSE' if role == 'muse' else 'SEAMLESS'}_MODEL_ID."
        )
    raise AIConfigurationError(
        f"Plusieurs modèles possibles pour {ROLE_LABEL[role]} ({', '.join(matches)}). "
        f"Renseignez {'MUSE' if role == 'muse' else 'SEAMLESS'}_MODEL_ID."
    )


def post_json(url, body, timeout, label):
    try:
        r = requests.post(url, headers=headers(), json=body, timeout=timeout, verify=settings.AI_VERIFY_SSL)
    except requests.Timeout:
        raise AIServiceError(f"Délai d'attente dépassé lors de l'appel à {label}.")
    except requests.RequestException as exc:
        raise AIServiceError(f"Erreur réseau vers {label} : {exc.__class__.__name__}.")
    return r
