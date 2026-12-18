"""
Diagnostic de la plateforme IA (à lancer sur la machine qui a accès à l'endpoint).

    python manage.py ai_check                     # modèles, Muse texte, appel d'outils, vision
    python manage.py ai_check --audio test.wav    # + transcription Seamless d'un vrai enregistrement

N'affiche jamais la clé API.
"""
import io
import json
import time

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw

from reports.services import platform
from reports.services.muse_service import MuseService
from reports.services.seamless_service import SeamlessService
from reports.services.tools import TOOL_SCHEMAS


class Command(BaseCommand):
    help = "Vérifie la connexion aux modèles Meta (Muse Glimmer 30B, Seamless M4T v2)."

    def add_arguments(self, parser):
        parser.add_argument("--audio", help="Chemin d'un enregistrement en français (wav, mp3, m4a, webm)")

    def ok(self, msg):
        self.stdout.write(self.style.SUCCESS("  OK  ") + msg)

    def ko(self, msg):
        self.stdout.write(self.style.ERROR("  ÉCHEC ") + msg)

    def step(self, title, fn):
        self.stdout.write(f"\n> {title}")
        t = time.monotonic()
        try:
            out = fn()
            self.ok(f"{out}  ({int((time.monotonic() - t) * 1000)} ms)")
            return True
        except Exception as exc:  # diagnostic : on affiche l'erreur et on continue
            self.ko(f"{exc.__class__.__name__} : {exc}")
            return False

    def handle(self, *args, **opts):
        self.stdout.write(f"AI_MODE={settings.AI_MODE}  AI_BASE_URL={settings.AI_BASE_URL or '(vide)'}  "
                          f"clé={'définie' if settings.AI_PLATFORM_API_KEY else 'ABSENTE'}")
        self.step("Liste des modèles (GET /models)", lambda: ", ".join(platform.list_models(force=True)))
        self.step("Modèle Muse retenu", lambda: platform.resolve_model("muse"))
        self.step("Modèle Seamless retenu", lambda: platform.resolve_model("seamless"))

        muse = MuseService()
        self.step("Muse : réponse texte", lambda: (muse.chat([{"role": "user", "content": "Réponds juste : bonjour"}])["content"] or "")[:80])

        def tool_test():
            r = muse.chat([{"role": "system", "content": "Tu es un agent. Utilise les outils."},
                           {"role": "user", "content": "Signalement : ordures devant l'école, à Pikine. Cherche les doublons."}],
                          tools=TOOL_SCHEMAS)
            calls = [(c["name"], c["arguments"]) for c in r["tool_calls"]]
            if not calls:
                raise RuntimeError(f"aucun outil appelé. Réponse : {(r['content'] or '')[:120]}")
            return f"protocole={r['tool_protocol']}  appels={json.dumps(calls, ensure_ascii=False)[:200]}"
        self.step("Muse : appel d'outils", tool_test)

        def vision_test():
            buf = io.BytesIO()
            img = Image.new("RGB", (320, 240), (40, 90, 160))
            ImageDraw.Draw(img).rectangle((100, 80, 220, 160), fill=(230, 30, 30))
            img.save(buf, "PNG")
            f = ContentFile(buf.getvalue(), name="test.png")
            r = muse.analyze_image(f, "Que vois-tu sur cette image ?")
            return f"{r['image_assessment']} — {r['summary'][:100]}"
        if settings.MUSE_SUPPORTS_VISION:
            self.step("Muse : vision (image de test)", vision_test)

        if opts.get("audio"):
            def audio_test():
                with open(opts["audio"], "rb") as fh:
                    f = ContentFile(fh.read(), name=opts["audio"])
                r = SeamlessService().transcribe_audio(f)
                return f"« {r['text'][:200]} »"
            self.step("Seamless : transcription", audio_test)
        else:
            self.stdout.write("\n(Ajoutez --audio chemin.wav pour tester Seamless avec un vrai enregistrement.)")
