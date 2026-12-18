import mimetypes
from collections import Counter
from datetime import datetime, timedelta

from django.conf import settings
from django.db import connection
from django.db.models import Count, Q
from django.db.models.functions import Coalesce
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import AdminNote, Category, Report, ReportStatus, ReportStatusHistory, Severity
from .permissions import IsStaffAdmin
from .serializers import (AdminNoteSerializer, AdminReportDetailSerializer, AdminReportListSerializer,
                          ClarifySerializer, NoteCreateSerializer, PublicReportSerializer,
                          ReportCreateSerializer, StatusUpdateSerializer, TrackMediaSerializer, TrackSerializer)
from .services.pipeline import resume_with_clarification, process_report

GENERIC_TRACK_ERROR = "Référence ou code de suivi incorrect."


def _ai_config_status():
    base_ok = bool(settings.AI_PLATFORM_API_KEY and (settings.AI_BASE_URL or settings.MUSE_API_URL))
    return {
        "mode": settings.AI_MODE,
        "platform": "unifiée" if settings.AI_BASE_URL else "séparée",
        "seamless_configured": bool(settings.AI_PLATFORM_API_KEY and (settings.AI_BASE_URL or settings.SEAMLESS_API_URL)),
        "muse_configured": base_ok,
        "model_ids": "explicites" if (settings.MUSE_MODEL_ID and settings.SEAMLESS_MODEL_ID) else "détection automatique",
    }


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT 1")
            db = "ok"
        except Exception:
            db = "error"
        return Response({"status": "ok" if db == "ok" else "degraded", "database": db,
                         "database_engine": connection.vendor, "ai": _ai_config_status(),
                         "time": timezone.now().isoformat()})


class PublicStatsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Report.objects.all()
        by_cat = (qs.annotate(cat=Coalesce("detected_category", "category_selected"))
                  .values("cat").annotate(n=Count("id")))
        return Response({
            "total": qs.count(),
            "resolved": qs.filter(report_status=ReportStatus.RESOLVED).count(),
            "in_progress": qs.filter(report_status=ReportStatus.IN_PROGRESS).count(),
            "by_category": {(r["cat"] or "unclassified"): r["n"] for r in by_cat},
            "ai_mode": settings.AI_MODE,
        })


class ReportCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "report_submit"

    def post(self, request):
        serializer = ReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = serializer.save()
        code = report._plain_tracking_code
        process_report(report)  # pipeline synchrone ; le dossier est déjà enregistré
        data = PublicReportSerializer(report).data
        data["tracking_code"] = code
        return Response(data, status=status.HTTP_201_CREATED)


def _find_tracked(reference, code):
    report = Report.objects.filter(reference=(reference or "").strip().upper()).first()
    if not report or not report.check_tracking_code(code):
        return None
    return report


class TrackView(APIView):
    """Suivi citoyen. POST conseillé (le code ne figure pas dans l'URL) ; GET conservé pour compatibilité."""
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "track"

    def _handle(self, data):
        s = TrackSerializer(data=data)
        s.is_valid(raise_exception=True)
        report = _find_tracked(s.validated_data["reference"], s.validated_data["code"])
        if not report:
            return Response({"detail": GENERIC_TRACK_ERROR}, status=status.HTTP_404_NOT_FOUND)
        return Response(PublicReportSerializer(report).data)

    def get(self, request):
        return self._handle(request.query_params)

    def post(self, request):
        return self._handle(request.data)


class ClarifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "track"

    def post(self, request):
        s = ClarifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        report = _find_tracked(s.validated_data["reference"], s.validated_data["code"])
        if not report:
            return Response({"detail": GENERIC_TRACK_ERROR}, status=status.HTTP_404_NOT_FOUND)
        if report.processing_status != "awaiting_clarification" or report.clarification_answer:
            return Response({"detail": "Aucune précision n'est attendue pour ce signalement."},
                            status=status.HTTP_400_BAD_REQUEST)
        resume_with_clarification(report, s.validated_data["answer"])
        return Response(PublicReportSerializer(report).data)


def _media_response(report, kind):
    f = report.image if kind == "image" else report.audio
    if not f:
        return Response({"detail": "Fichier absent."}, status=status.HTTP_404_NOT_FOUND)
    content_type = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
    resp = FileResponse(f.open("rb"), content_type=content_type)
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


class TrackMediaView(APIView):
    """Médias accessibles au citoyen uniquement avec référence + code de suivi."""
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "track"

    def post(self, request):
        s = TrackMediaSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        report = _find_tracked(s.validated_data["reference"], s.validated_data["code"])
        if not report:
            return Response({"detail": GENERIC_TRACK_ERROR}, status=status.HTTP_404_NOT_FOUND)
        return _media_response(report, s.validated_data["kind"])


class LoginView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class MeView(APIView):
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        u = request.user
        return Response({"username": u.username, "full_name": u.get_full_name(), "is_staff": u.is_staff})


# ---------------------------------------------------------------------------
# Administration
# ---------------------------------------------------------------------------
class DashboardView(APIView):
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        qs = Report.objects.all()
        status_counts = {r["report_status"]: r["n"] for r in qs.values("report_status").annotate(n=Count("id"))}
        cat_counts = {r["cat"]: r["n"] for r in qs.annotate(cat=Coalesce("detected_category", "category_selected"))
                      .values("cat").annotate(n=Count("id"))}
        sev_counts = {r["severity"]: r["n"] for r in qs.values("severity").annotate(n=Count("id"))}

        # Évolution sur 14 jours (calculée en Python : indépendante des tables de fuseaux PostgreSQL)
        days = 14
        today = timezone.localdate()
        start = today - timedelta(days=days - 1)
        since = timezone.make_aware(datetime.combine(start, datetime.min.time()))
        per_day = Counter(timezone.localtime(d).date() for d in qs.filter(created_at__gte=since)
                          .values_list("created_at", flat=True))
        timeline = [{"date": (start + timedelta(days=i)).isoformat(), "count": per_day.get(start + timedelta(days=i), 0)}
                    for i in range(days)]

        return Response({
            "total": qs.count(),
            "new": status_counts.get("new", 0),
            "pending": status_counts.get("pending", 0),
            "in_progress": status_counts.get("in_progress", 0),
            "resolved": status_counts.get("resolved", 0),
            "rejected": status_counts.get("rejected", 0),
            "needs_human_review": qs.filter(needs_human_review=True)
                                    .exclude(report_status__in=["resolved", "rejected"]).count(),
            "awaiting_clarification": qs.filter(processing_status="awaiting_clarification").count(),
            "by_category": [{"key": c.value, "label": c.label, "count": cat_counts.get(c.value, 0)} for c in Category]
                           + ([{"key": None, "label": "Non classé", "count": cat_counts[None]}] if cat_counts.get(None) else []),
            "by_severity": [{"key": s.value, "label": s.label, "count": sev_counts.get(s.value, 0)} for s in Severity]
                           + ([{"key": None, "label": "Non évaluée", "count": sev_counts[None]}] if sev_counts.get(None) else []),
            "timeline": timeline,
            "ai": _ai_config_status(),
        })


class AdminReportListView(generics.ListAPIView):
    permission_classes = [IsStaffAdmin]
    serializer_class = AdminReportListSerializer

    def get_queryset(self):
        qs = Report.objects.all()
        p = self.request.query_params
        if p.get("category"):
            qs = qs.filter(Q(detected_category=p["category"]) |
                           Q(detected_category__isnull=True, category_selected=p["category"]))
        if p.get("severity"):
            qs = qs.filter(severity=p["severity"])
        if p.get("report_status"):
            qs = qs.filter(report_status=p["report_status"])
        if p.get("needs_review") in ("1", "true"):
            qs = qs.filter(needs_human_review=True)
        if p.get("search"):
            term = p["search"].strip()
            qs = qs.filter(Q(reference__icontains=term) | Q(location__icontains=term))
        if p.get("date"):
            try:
                d = datetime.strptime(p["date"], "%Y-%m-%d").date()
                start = timezone.make_aware(datetime.combine(d, datetime.min.time()))
                qs = qs.filter(created_at__gte=start, created_at__lt=start + timedelta(days=1))
            except ValueError:
                pass
        return qs


class AdminReportDetailView(generics.RetrieveAPIView):
    permission_classes = [IsStaffAdmin]
    serializer_class = AdminReportDetailSerializer
    queryset = Report.objects.all()
    lookup_field = "pk"


class AdminReportStatusView(APIView):
    permission_classes = [IsStaffAdmin]

    def patch(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        s = StatusUpdateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        new = s.validated_data["report_status"]
        if new != report.report_status:
            ReportStatusHistory.objects.create(report=report, old_status=report.report_status, new_status=new,
                                               changed_by=request.user, comment=s.validated_data.get("comment", ""))
            report.report_status = new
            report.save(update_fields=["report_status", "updated_at"])
        return Response(AdminReportDetailSerializer(report).data)


class AdminReportNoteView(APIView):
    permission_classes = [IsStaffAdmin]

    def post(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        s = NoteCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        note = AdminNote.objects.create(report=report, author=request.user, content=s.validated_data["content"])
        report.admin_note = note.content  # dernière note, champ de synthèse
        report.save(update_fields=["admin_note", "updated_at"])
        return Response(AdminNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class AdminReportMediaView(APIView):
    permission_classes = [IsStaffAdmin]

    def get(self, request, pk, kind):
        if kind not in ("image", "audio"):
            return Response({"detail": "Type de média inconnu."}, status=status.HTTP_404_NOT_FOUND)
        return _media_response(get_object_or_404(Report, pk=pk), kind)
