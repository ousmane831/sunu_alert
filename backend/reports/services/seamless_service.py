"""
SeamlessService — Seamless M4T v2 (Meta) : voix -> texte.

La plateforme des organisateurs expose tous les modèles derrière une API compatible OpenAI
(sans route /audio/transcriptions). Par défaut (SEAMLESS_REQUEST_MODE=chat), l'audio est
envoyé en WAV base64 dans /chat/completions (partie de message `input_audio`).
Le mode "transcriptions" (multipart sur /audio/transcriptions) reste disponible.
Aucune autre solution de transcription n'est utilisée.
"""
import base64
import time

import requests
from django.conf import settings

from .audio import to_wav_16k
from .platform import (AIConfigurationError, AIServiceError, endpoint, headers, post_json, raise_for_status,
                       resolve_model)

# Codes de langue Seamless (ISO 639-3). Le wolof n'est PAS pris en charge par seamless-m4t-v2-large.
SUPPORTED_SOURCE_LANGUAGES = {"fr": "fra"}

__all__ = ["SeamlessService", "AIConfigurationError", "AIServiceError", "SUPPORTED_SOURCE_LANGUAGES"]

INSTRUCTION = ("Transcris fidèlement ce message vocal en français. "
               "Réponds uniquement par la transcription, sans commentaire.")


class SeamlessService:
    label = "Seamless M4T v2"

    def __init__(self):
        self.mode = settings.SEAMLESS_REQUEST_MODE
        path = "/audio/transcriptions" if self.mode == "transcriptions" else "/chat/completions"
        self.api_url = endpoint(settings.SEAMLESS_API_URL, path)
        self.timeout = settings.AI_REQUEST_TIMEOUT
        self._model = None

    def check_configuration(self):
        missing = [n for n, v in (("AI_BASE_URL (ou SEAMLESS_API_URL)", self.api_url),
                                  ("AI_PLATFORM_API_KEY", settings.AI_PLATFORM_API_KEY)) if not v]
        if missing:
            raise AIConfigurationError("Seamless M4T v2 n'est pas configuré (variables manquantes : " + ", ".join(missing) + ").")
        self._model = resolve_model("seamless")
        return self._model

    def transcribe_audio(self, audio_file, source_language="fr", target_language="fra") -> dict:
        model = self.check_configuration()
        if source_language not in SUPPORTED_SOURCE_LANGUAGES:
            raise AIServiceError("Langue source non prise en charge par Seamless M4T v2.")
        wav = to_wav_16k(audio_file)
        start = time.monotonic()
        if self.mode == "transcriptions":
            text = self._call_transcriptions(model, wav, SUPPORTED_SOURCE_LANGUAGES[source_language])
        else:
            text = self._call_chat(model, wav, SUPPORTED_SOURCE_LANGUAGES[source_language], target_language)
        return {"text": text.strip(), "language": "fra", "model": model,
                "duration_ms": int((time.monotonic() - start) * 1000)}

    # ---- Protocole ----
    def _call_chat(self, model, wav, src_lang, tgt_lang):
        body = {
            "model": model,
            "temperature": 0,
            "messages": [{"role": "user", "content": [
                {"type": "input_audio", "input_audio": {"data": base64.b64encode(wav).decode("ascii"), "format": "wav"}},
                {"type": "text", "text": INSTRUCTION},
            ]}],
            # Paramètres propres à Seamless, ignorés par les serveurs qui ne les connaissent pas
            "src_lang": src_lang,
            "tgt_lang": tgt_lang,
        }
        r = post_json(self.api_url, body, self.timeout, self.label)
        if r.status_code == 400 and "src_lang" in (r.text or ""):
            body.pop("src_lang"), body.pop("tgt_lang")
            r = post_json(self.api_url, body, self.timeout, self.label)
        raise_for_status(r, self.label)
        try:
            content = r.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise AIServiceError("Réponse de Seamless M4T v2 dans un format non reconnu.")
        if isinstance(content, list):
            content = " ".join(p.get("text", "") for p in content if isinstance(p, dict))
        if not isinstance(content, str):
            raise AIServiceError("Réponse de Seamless M4T v2 sans texte.")
        return content

    def _call_transcriptions(self, model, wav, src_lang):
        try:
            r = requests.post(self.api_url, headers=headers(json_body=False), timeout=self.timeout,
                              files={"file": ("audio.wav", wav, "audio/wav")},
                              data={"model": model, "language": "fr", "src_lang": src_lang},
                              verify=settings.AI_VERIFY_SSL)
        except requests.Timeout:
            raise AIServiceError("Délai d'attente dépassé lors de l'appel à Seamless M4T v2.")
        except requests.RequestException as exc:
            raise AIServiceError(f"Erreur réseau vers Seamless M4T v2 : {exc.__class__.__name__}.")
        raise_for_status(r, self.label)
        try:
            payload = r.json()
        except ValueError:
            raise AIServiceError("Réponse de Seamless M4T v2 illisible (JSON attendu).")
        text = payload.get("text") or payload.get("transcription")
        if not isinstance(text, str):
            raise AIServiceError("Réponse de Seamless M4T v2 sans champ de transcription reconnu.")
        return text
