"""
Tests SUNU ALERT (mode DEMO). Exécution : python manage.py test reports
"""
import io
import shutil
import struct
import tempfile
from datetime import date

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from .models import KnowledgeEntry, Report
from .services.agent import AgentContext
from .services.tools import search_knowledge

TMP_MEDIA = tempfile.mkdtemp()


def make_image(name="photo_ordures.jpg", fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (120, 90, 40)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def make_wav(name="message.wav"):
    data = b"\x00\x00" * 800
    header = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack(
        "<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16) + b"data" + struct.pack("<I", len(data))
    return SimpleUploadedFile(name, header + data, content_type="audio/wav")


@override_settings(MEDIA_ROOT=TMP_MEDIA, AI_MODE="demo")
class BaseTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()  # remet à zéro la limitation de débit entre les tests
        self.client = APIClient()

    def submit(self, **data):
        return self.client.post("/api/reports/", data, format="multipart")


class PublicApiTests(BaseTest):
    def test_health(self):
        r = self.client.get("/api/health/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["database"], "ok")

    def test_empty_submission_rejected(self):
        r = self.submit(location="Pikine")
        self.assertEqual(r.status_code, 400)

    def test_text_only_full_sheet(self):
        r = self.submit(description="Beaucoup d'ordures devant l'école depuis une semaine", location="Pikine")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["processing_status"], "completed")
        self.assertEqual(r.data["detected_category"], "waste")
        self.assertEqual(r.data["severity"], "high")
        self.assertIn("confirmer", r.data["responsible_service"])
        self.assertEqual(r.data["ai_mode"], "demo")
        self.assertTrue(all(s["mode"] == "demo" for s in r.data["agent_trace"]))
        self.assertTrue(r.data["tracking_code"])
        report = Report.objects.get(reference=r.data["reference"])
        self.assertNotEqual(report.tracking_code_hash, r.data["tracking_code"])  # hash uniquement

    def test_image_only(self):
        r = self.submit(image=make_image(), location="Guédiawaye")
        self.assertEqual(r.status_code, 201, r.data)
        tools = [s["tool"] for s in r.data["agent_trace"]]
        self.assertIn("analyze_image", tools)
        self.assertNotIn("transcribe_audio", tools)
        self.assertEqual(r.data["image_assessment"], "problem_visible")

    def test_audio_only_location_from_text(self):
        r = self.submit(audio=make_wav(), location="Rufisque")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["transcription_status"], "success")
        self.assertEqual(r.data["processing_status"], "completed")

    def test_all_combinations_accepted(self):
        combos = [
            {"description": "Lampadaire en panne dans la rue", "image": make_image("lampadaire.jpg")},
            {"description": "La route est pleine de nids de poule", "audio": make_wav()},
            {"image": make_image(), "audio": make_wav()},
            {"description": "Inondation dans le quartier", "image": make_image("inondation.png", "PNG"), "audio": make_wav()},
        ]
        for data in combos:
            r = self.submit(location="Dakar", **data)
            self.assertEqual(r.status_code, 201, r.data)
            self.assertIn(r.data["processing_status"], ("completed", "partial"))

    def test_invalid_image_rejected(self):
        bad = SimpleUploadedFile("fake.jpg", b"not an image", content_type="image/jpeg")
        r = self.submit(image=bad, description="test description")
        self.assertEqual(r.status_code, 400)

    def test_invalid_audio_rejected(self):
        bad = SimpleUploadedFile("fake.mp3", b"hello world, not audio", content_type="audio/mpeg")
        r = self.submit(audio=bad)
        self.assertEqual(r.status_code, 400)

    def test_tracking_requires_code(self):
        r = self.submit(description="Ordures au marché de Pikine", location="Pikine")
        ref, code = r.data["reference"], r.data["tracking_code"]
        self.assertEqual(self.client.post("/api/reports/track/", {"reference": ref, "code": "WRONG"}).status_code, 404)
        ok = self.client.post("/api/reports/track/", {"reference": ref, "code": code})
        self.assertEqual(ok.status_code, 200)
        self.assertNotIn("admin_note", ok.data)
        self.assertEqual(self.client.get("/api/reports/track/", {"reference": ref, "code": code}).status_code, 200)

    def test_public_stats(self):
        self.submit(description="Ordures devant la mairie", location="Thiès")
        r = self.client.get("/api/public/stats/")
        self.assertEqual(r.data["total"], 1)


class AgentScenarioTests(BaseTest):
    def test_search_knowledge_returns_verified_source_and_records_reference(self):
        report = Report(ai_analysis={})
        ctx = AgentContext(report, "demo")

        result = search_knowledge(ctx, {"query": "assainissement eaux pluviales Dakar"})

        self.assertEqual(result["status"], "success")
        source = result["data"]["results"][0]
        self.assertEqual(source["source_url"], "https://onas.sn/a-propos")
        self.assertIn("réorganisation", source["excerpt"])
        self.assertEqual(report.ai_analysis["knowledge_references"][0]["entry_id"], source["entry_id"])

    def test_search_knowledge_excludes_inactive_entries(self):
        KnowledgeEntry.objects.create(
            title="Zanzibar canal",
            content="Référence zanzibar non approuvée.",
            territory="Dakar",
            source_name="Source non vérifiée",
            source_url="https://example.invalid/zanzibar",
            last_verified_at=date(2026, 12, 18),
            is_active=False,
        )
        ctx = AgentContext(Report(ai_analysis={}), "demo")

        result = search_knowledge(ctx, {"query": "zanzibar"})

        self.assertEqual(result["status"], "skipped")
        self.assertNotIn("knowledge_references", ctx.report.ai_analysis)

    def test_jury_scenario_clarification_then_sheet(self):
        """Audio + photo, sans localisation : l'agent pose une question puis termine."""
        r = self.submit(image=make_image(), audio=make_wav())
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["processing_status"], "awaiting_clarification")
        tools = [s["tool"] for s in r.data["agent_trace"]]
        self.assertEqual(tools, ["transcribe_audio", "analyze_image", "check_consistency", "request_clarification"])
        self.assertTrue(r.data["needs_human_review"])
        ref, code = r.data["reference"], r.data["tracking_code"]

        r2 = self.client.post("/api/reports/clarify/", {"reference": ref, "code": code,
                                                         "answer": "Pikine, devant l'école élémentaire du quartier"})
        self.assertEqual(r2.status_code, 200, r2.data)
        self.assertEqual(r2.data["processing_status"], "completed")
        self.assertEqual(r2.data["detected_category"], "waste")
        self.assertEqual(r2.data["severity"], "high")
        tools = [s["tool"] for s in r2.data["agent_trace"]]
        self.assertEqual(tools[-2:], ["find_similar_reports", "generate_report_sheet"])
        self.assertLessEqual(len(tools), 6)
        # une seule question
        r3 = self.client.post("/api/reports/clarify/", {"reference": ref, "code": code, "answer": "encore"})
        self.assertEqual(r3.status_code, 400)

    def test_location_extracted_from_text_is_not_invented(self):
        r = self.submit(description="Je suis à Pikine, il y a des ordures partout")
        self.assertEqual(r.data["processing_status"], "completed")
        self.assertEqual(r.data["location"], "Pikine")

    def test_wolof_audio_not_transcribed(self):
        r = self.submit(audio=make_wav(), audio_language="wo")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["transcription_status"], "unsupported_language")
        self.assertIsNone(r.data["transcription"])
        self.assertTrue(r.data["needs_human_review"])
        self.assertIn("Audio à écouter par un agent parlant wolof", r.data["review_reasons"])
        self.assertEqual(r.data["processing_status"], "awaiting_clarification")
        self.assertIn("wolof", r.data["clarification_question"])
        self.assertTrue(Report.objects.get(reference=r.data["reference"]).audio)  # audio conservé

    def test_unreliable_transcription(self):
        r = self.submit(audio=make_wav("bruit.wav"), description="Problème de route à Mbour", location="Mbour")
        self.assertEqual(r.data["transcription_status"], "unreliable")
        self.assertTrue(r.data["needs_human_review"])
        self.assertEqual(r.data["detected_category"], "infrastructure")  # transcription non utilisée

    def test_photo_only_no_problem_no_invented_sheet(self):
        r = self.submit(image=make_image("rue_propre.jpg"), location="Yoff")
        self.assertEqual(r.data["image_assessment"], "no_problem_visible")
        self.assertEqual(r.data["processing_status"], "awaiting_clarification")
        self.assertIsNone(r.data["title_generated"])
        self.assertIn("Nous ne voyons pas de problème", r.data["clarification_question"])

    def test_photo_no_problem_with_text_goes_to_review(self):
        r = self.submit(image=make_image("rue_propre.jpg"), location="Yoff",
                        description="Le lampadaire ne marche plus la nuit")
        self.assertEqual(r.data["processing_status"], "completed")
        self.assertEqual(r.data["report_status"], "new")  # jamais rejeté par l'IA
        self.assertTrue(r.data["needs_human_review"])
        self.assertEqual(r.data["detected_category"], "lighting")

    def test_immediate_danger_critical(self):
        r = self.submit(image=make_image("cable_danger.jpg"), location="Médina",
                        description="Un câble électrique est tombé par terre")
        self.assertEqual(r.data["severity"], "critical")
        self.assertTrue(r.data["immediate_danger"])
        self.assertTrue(r.data["needs_human_review"])

    def test_duplicate_detected_not_merged(self):
        first = self.submit(description="Ordures devant le marché", location="Pikine")
        second = self.submit(description="Encore des ordures devant le marché", location="Pikine")
        rep = Report.objects.get(reference=second.data["reference"])
        self.assertEqual(rep.possible_duplicate_of.reference, first.data["reference"])
        self.assertTrue(rep.needs_human_review)
        self.assertEqual(Report.objects.count(), 2)

    def test_wolof_text_confidence_capped(self):
        r = self.submit(description="Mbalit bi dafa bari lool fii ci kanam école bi", location="Pikine")
        self.assertLessEqual(r.data["confidence"], 0.5)
        self.assertTrue(r.data["language_unverified"])
        self.assertTrue(r.data["needs_human_review"])

    @override_settings(AI_MODE="real", AI_BASE_URL="", MUSE_API_URL="", MUSE_MODEL_ID="", AI_PLATFORM_API_KEY="")
    def test_real_mode_without_config_fails_explicitly(self):
        r = self.submit(description="Ordures devant l'école", location="Pikine")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["processing_status"], "failed")
        self.assertIn("pas configuré", r.data["ai_error"])
        self.assertIsNone(r.data["title_generated"])  # aucune fiche simulée en mode réel
        self.assertEqual(r.data["description_originale"], "Ordures devant l'école")  # données conservées


class AdminApiTests(BaseTest):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user("admin_test", password="Sunu-Test-2026!", is_staff=True)
        User.objects.create_user("citoyen", password="Sunu-Test-2026!", is_staff=False)
        self.submit(description="Ordures devant l'école", location="Pikine")
        self.report = Report.objects.first()

    def login(self, username="admin_test"):
        r = self.client.post("/api/auth/token/", {"username": username, "password": "Sunu-Test-2026!"})
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def test_admin_routes_require_auth(self):
        for url in ["/api/admin/dashboard/", "/api/admin/reports/", f"/api/admin/reports/{self.report.pk}/"]:
            self.assertEqual(self.client.get(url).status_code, 401)

    def test_non_staff_forbidden(self):
        self.login("citoyen")
        self.assertEqual(self.client.get("/api/admin/dashboard/").status_code, 403)

    def test_dashboard_and_list(self):
        self.login()
        d = self.client.get("/api/admin/dashboard/").data
        self.assertEqual(d["total"], 1)
        self.assertEqual(d["new"], 1)
        self.assertEqual(sum(t["count"] for t in d["timeline"]), 1)
        lst = self.client.get("/api/admin/reports/", {"category": "waste", "search": self.report.reference[:8]})
        self.assertEqual(lst.data["count"], 1)
        self.assertEqual(self.client.get("/api/admin/reports/", {"report_status": "resolved"}).data["count"], 0)

    def test_status_change_and_note(self):
        self.login()
        url = f"/api/admin/reports/{self.report.pk}/"
        r = self.client.patch(url + "status/", {"report_status": "in_progress"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["report_status"], "in_progress")
        self.assertEqual(len(r.data["status_history"]), 1)
        n = self.client.post(url + "note/", {"content": "Équipe prévenue"}, format="json")
        self.assertEqual(n.status_code, 201)
        detail = self.client.get(url).data
        self.assertEqual(detail["admin_note"], "Équipe prévenue")
        self.assertEqual(self.client.patch(url + "status/", {"report_status": "bogus"}, format="json").status_code, 400)


@override_settings(AI_MODE="real", AI_BASE_URL="", MUSE_API_URL="http://muse.invalid/v1/chat", MUSE_MODEL_ID="muse-glimmer-30b",
                   AI_PLATFORM_API_KEY="test-key", SEAMLESS_API_URL="", SEAMLESS_MODEL_ID="")
class RealModeAgentLoopTests(BaseTest):
    """La boucle REAL est testée avec un Muse simulé par unittest.mock (aucun appel réseau)."""

    def _call(self, name, args):
        return {"content": None, "tool_calls": [{"id": name, "name": name, "arguments": args}],
                "raw_message": {"role": "assistant", "content": None}}

    def test_muse_drives_tools(self):
        from unittest import mock
        replies = [
            self._call("find_similar_reports", {"category": "waste", "location": "Pikine", "reason": "Doublons ?"}),
            self._call("generate_report_sheet", {"reason": "Conclure", "data": {
                "category": "waste", "severity": "high", "title": "Dépôt d'ordures devant une école – Pikine",
                "description": "Dépôt d'ordures signalé devant une école.", "responsible_service": "Service propreté",
                "recommendation": "Enlèvement", "confidence": 0.82, "location": "Pikine"}}),
        ]
        with mock.patch("reports.services.muse_service.MuseService.chat", side_effect=replies) as chat:
            r = self.submit(description="Ordures devant l'école", location="Pikine")
        self.assertEqual(chat.call_count, 2)
        self.assertEqual(r.data["processing_status"], "completed")
        self.assertEqual([s["tool"] for s in r.data["agent_trace"]], ["find_similar_reports", "generate_report_sheet"])
        self.assertTrue(all(s["mode"] == "real" for s in r.data["agent_trace"]))
        self.assertEqual(r.data["agent_trace"][0]["reason"], "Doublons ?")
        self.assertIn("confirmer", r.data["responsible_service"])

    def test_seamless_missing_is_explicit_error_not_simulation(self):
        from unittest import mock
        replies = [
            self._call("transcribe_audio", {"report_id": "x"}),
            self._call("generate_report_sheet", {"data": {
                "category": "waste", "severity": "medium", "title": "T", "description": "D", "confidence": 0.7}}),
        ]
        with mock.patch("reports.services.muse_service.MuseService.chat", side_effect=replies):
            r = self.submit(audio=make_wav(), description="Ordures au marché", location="Pikine")
        self.assertEqual(r.data["transcription_status"], "failed")
        self.assertIsNone(r.data["transcription"])
        self.assertEqual(r.data["processing_status"], "partial")
        self.assertIn("pas configuré", r.data["agent_trace"][0]["output_summary"])

    def test_muse_invented_location_is_refused(self):
        from unittest import mock
        replies = [self._call("generate_report_sheet", {"data": {
            "category": "waste", "severity": "medium", "title": "T", "description": "D", "confidence": 0.9,
            "location": "Keur Massar"}})]
        with mock.patch("reports.services.muse_service.MuseService.chat", side_effect=replies):
            r = self.submit(description="Il y a des ordures partout")
        self.assertEqual(r.data["processing_status"], "awaiting_clarification")
        self.assertEqual(r.data["location"], "")

    def test_muse_network_error_keeps_report(self):
        from unittest import mock
        from reports.services.seamless_service import AIServiceError
        with mock.patch("reports.services.muse_service.MuseService.chat", side_effect=AIServiceError("HTTP 503")):
            r = self.submit(description="Ordures devant l'école", location="Pikine")
        self.assertEqual(r.status_code, 201)
        self.assertIn(r.data["processing_status"], ("partial", "failed"))
        self.assertIsNone(r.data["title_generated"])
        self.assertTrue(r.data["needs_human_review"])


class FakePlatform:
    """Simule le serveur compatible OpenAI des organisateurs (aucun appel réseau)."""

    MODELS = ["meta/muse-glimmer-30b", "facebook/seamless-m4t-v2-large"]

    def __init__(self, native_tools=True):
        self.native_tools = native_tools
        self.calls = []
        self.agent_turn = 0

    @staticmethod
    def _resp(status, payload):
        from unittest import mock
        r = mock.Mock(status_code=status, text=__import__("json").dumps(payload))
        r.json.return_value = payload
        return r

    def _msg(self, content=None, tool=None):
        m = {"role": "assistant", "content": content}
        if tool:
            m["tool_calls"] = [{"id": f"c{self.agent_turn}", "type": "function",
                                "function": {"name": tool[0], "arguments": __import__("json").dumps(tool[1])}}]
        return self._resp(200, {"choices": [{"message": m}], "model": "x", "usage": {}})

    def get(self, url, **kw):
        return self._resp(200, {"data": [{"id": m} for m in self.MODELS]})

    def post(self, url, json=None, **kw):
        import json as js
        self.calls.append(json)
        model = json["model"]
        text = js.dumps(json["messages"], ensure_ascii=False)
        if "seamless" in model:
            return self._msg("Bonjour, il y a beaucoup d'ordures devant notre école à Pikine.")
        if "tools" in json and not self.native_tools:
            return self._resp(400, {"message": '"auto" tool choice requires --enable-auto-tool-choice'})
        if "image_url" in text:
            return self._msg('{"image_assessment": "problem_visible", "summary": "Amas de déchets sur le trottoir", '
                             '"detected_category": "waste", "immediate_danger": false}')
        if "Compare la description" in text:
            return self._msg('{"consistent": true, "explanation": "Concordant"}')
        plan = [("transcribe_audio", {"report_id": "x", "reason": "Un audio est fourni"}),
                ("analyze_image", {"report_id": "x", "question": "Y a-t-il des déchets ?", "reason": "Photo fournie"}),
                ("generate_report_sheet", {"reason": "Conclure", "data": {
                    "category": "waste", "severity": "high", "title": "Dépôt d'ordures devant une école – Pikine",
                    "description": "Dépôt d'ordures signalé devant une école.", "responsible_service": "Service propreté",
                    "recommendation": "Enlèvement", "confidence": 0.8, "location": "Pikine"}})]
        step = plan[min(self.agent_turn, len(plan) - 1)]
        self.agent_turn += 1
        if "tools" in json:
            return self._msg(None, step)
        return self._msg(js.dumps({"tool": step[0], "arguments": step[1]}, ensure_ascii=False))


@override_settings(AI_MODE="real", AI_BASE_URL="https://plateforme.test/v1", AI_PLATFORM_API_KEY="k",
                   MUSE_API_URL="", SEAMLESS_API_URL="", MUSE_MODEL_ID="", SEAMLESS_MODEL_ID="",
                   SEAMLESS_REQUEST_MODE="chat", MUSE_TOOL_MODE="auto")
class UnifiedPlatformTests(BaseTest):
    def setUp(self):
        super().setUp()
        from reports.services import platform
        from reports.services.muse_service import MuseService
        platform._models_cache.update(ids=None, at=0, base=None)
        MuseService._native_tools_ok = None

    def _run(self, fake, **data):
        from unittest import mock
        with mock.patch("reports.services.platform.requests.post", side_effect=fake.post), \
             mock.patch("reports.services.platform.requests.get", side_effect=fake.get):
            return self.submit(**data)

    def test_models_discovered_and_full_pipeline(self):
        fake = FakePlatform()
        r = self._run(fake, image=make_image(), audio=make_wav(), description="Ordures devant l'école")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["processing_status"], "completed", r.data["agent_trace"])
        self.assertEqual(r.data["transcription_status"], "success")
        self.assertIn("Pikine", r.data["transcription"])
        self.assertEqual(r.data["location"], "Pikine")  # trouvée dans la transcription, non inventée
        self.assertEqual([s["tool"] for s in r.data["agent_trace"]],
                         ["transcribe_audio", "analyze_image", "generate_report_sheet"])
        self.assertTrue(all(s["mode"] == "real" for s in r.data["agent_trace"]))
        seamless_call = next(c for c in fake.calls if "seamless" in c["model"])
        audio_part = seamless_call["messages"][0]["content"][0]
        self.assertEqual(audio_part["type"], "input_audio")
        self.assertEqual(audio_part["input_audio"]["format"], "wav")
        muse_calls = [c for c in fake.calls if "glimmer" in c["model"]]
        self.assertTrue(any(c.get("tool_choice") == "auto" for c in muse_calls))

    def test_json_tool_fallback_when_native_tools_refused(self):
        fake = FakePlatform(native_tools=False)
        r = self._run(fake, image=make_image(), audio=make_wav(), description="Ordures devant l'école")
        self.assertEqual(r.data["processing_status"], "completed", r.data["agent_trace"])
        self.assertEqual(r.data["detected_category"], "waste")
        self.assertTrue(any("tools" not in c and "glimmer" in c["model"] and "Pour appeler UN outil" in str(c["messages"])
                            for c in fake.calls))

    def test_missing_seamless_model_is_explicit(self):
        fake = FakePlatform()
        fake.MODELS = ["meta/muse-glimmer-30b"]
        r = self._run(fake, audio=make_wav(), description="Ordures devant l'école à Pikine")
        self.assertEqual(r.data["transcription_status"], "failed")
        self.assertIn("Seamless M4T v2 introuvable", r.data["agent_trace"][0]["output_summary"])
        self.assertIsNone(r.data["transcription"])  # jamais de transcription simulée
