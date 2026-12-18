from rest_framework import serializers

from .models import (AdminNote, AudioLanguage, Category, Report, ReportStatus, ReportStatusHistory)
from .services.validators import FileValidationError, validate_audio_file, validate_image_file


class ReportCreateSerializer(serializers.Serializer):
    description = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    category = serializers.ChoiceField(choices=Category.choices, required=False, allow_blank=True, allow_null=True)
    location = serializers.CharField(required=False, allow_blank=True, max_length=255)
    image = serializers.FileField(required=False, allow_null=True)
    audio = serializers.FileField(required=False, allow_null=True)
    audio_language = serializers.ChoiceField(choices=AudioLanguage.choices, required=False, allow_blank=True, allow_null=True)

    def validate_image(self, f):
        if f:
            try:
                validate_image_file(f)
            except FileValidationError as exc:
                raise serializers.ValidationError(str(exc))
        return f

    def validate_audio(self, f):
        if f:
            try:
                validate_audio_file(f)
            except FileValidationError as exc:
                raise serializers.ValidationError(str(exc))
        return f

    def validate(self, attrs):
        description = (attrs.get("description") or "").strip()
        if not description and not attrs.get("image") and not attrs.get("audio"):
            raise serializers.ValidationError(
                "Veuillez fournir au moins un contenu : une description, une photo ou un message vocal."
            )
        if description and len(description) < 5 and not attrs.get("image") and not attrs.get("audio"):
            raise serializers.ValidationError({"description": "La description est trop courte."})
        attrs["description"] = description
        return attrs

    def create(self, validated):
        audio = validated.get("audio")
        report = Report(
            description_originale=validated.get("description", ""),
            location=(validated.get("location") or "").strip(),
            category_selected=validated.get("category") or None,
            image=validated.get("image"),
            audio=audio,
            audio_language=(validated.get("audio_language") or "fr") if audio else None,
        )
        tracking_code = report.set_tracking_code()
        report.save()
        report._plain_tracking_code = tracking_code  # renvoyé une seule fois, jamais stocké en clair
        return report


def _public_trace(trace):
    cleaned = []
    for step in trace or []:
        step = dict(step)
        if step.get("tool") == "find_similar_reports":
            step["output_summary"] = "Recherche de signalements similaires effectuée."
        cleaned.append(step)
    return cleaned


class PublicReportSerializer(serializers.ModelSerializer):
    """Vue citoyenne : aucune note administrative, aucune information interne."""
    has_image = serializers.SerializerMethodField()
    has_audio = serializers.SerializerMethodField()
    agent_trace = serializers.SerializerMethodField()
    review_reasons = serializers.SerializerMethodField()
    image_summary = serializers.SerializerMethodField()
    immediate_danger = serializers.SerializerMethodField()
    language_unverified = serializers.SerializerMethodField()
    awaiting_clarification = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = [
            "reference", "created_at", "updated_at", "description_originale", "location", "category_selected",
            "has_image", "has_audio", "audio_language", "transcription", "transcription_status",
            "image_assessment", "image_summary", "detected_category", "title_generated", "description_generated",
            "severity", "responsible_service", "recommendation", "confidence", "needs_human_review",
            "review_reasons", "processing_status", "report_status", "ai_mode", "ai_error", "agent_trace",
            "agent_iterations", "clarification_question", "clarification_answer", "awaiting_clarification",
            "immediate_danger", "language_unverified",
        ]

    def get_has_image(self, obj):
        return bool(obj.image)

    def get_has_audio(self, obj):
        return bool(obj.audio)

    def get_agent_trace(self, obj):
        return _public_trace(obj.agent_trace)

    def get_review_reasons(self, obj):
        return [r for r in (obj.review_reasons or []) if "Doublon" not in r]

    def get_image_summary(self, obj):
        return ((obj.ai_analysis or {}).get("image") or {}).get("summary")

    def get_immediate_danger(self, obj):
        return bool((obj.ai_analysis or {}).get("immediate_danger"))

    def get_language_unverified(self, obj):
        return bool((obj.ai_analysis or {}).get("language_unverified"))

    def get_awaiting_clarification(self, obj):
        return obj.processing_status == "awaiting_clarification"


class StatusHistorySerializer(serializers.ModelSerializer):
    changed_by = serializers.CharField(source="changed_by.username", default=None)

    class Meta:
        model = ReportStatusHistory
        fields = ["old_status", "new_status", "changed_at", "changed_by", "comment"]


class AdminNoteSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source="author.username", default=None)

    class Meta:
        model = AdminNote
        fields = ["id", "content", "author", "created_at"]


class AdminReportListSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = ["id", "reference", "created_at", "category", "detected_category", "category_selected",
                  "location", "severity", "report_status", "processing_status", "needs_human_review",
                  "title_generated", "ai_mode"]

    def get_category(self, obj):
        return obj.effective_category


class AdminReportDetailSerializer(PublicReportSerializer):
    status_history = StatusHistorySerializer(many=True, read_only=True)
    notes = AdminNoteSerializer(many=True, read_only=True)
    possible_duplicate_of = serializers.SerializerMethodField()
    agent_trace = serializers.JSONField(read_only=True)
    review_reasons = serializers.JSONField(read_only=True)

    class Meta(PublicReportSerializer.Meta):
        fields = PublicReportSerializer.Meta.fields + [
            "id", "admin_note", "ai_analysis", "status_history", "notes", "possible_duplicate_of",
        ]

    def get_possible_duplicate_of(self, obj):
        if obj.possible_duplicate_of_id:
            dup = obj.possible_duplicate_of
            return {"id": str(dup.id), "reference": dup.reference} if dup else None
        return None


class StatusUpdateSerializer(serializers.Serializer):
    report_status = serializers.ChoiceField(choices=ReportStatus.choices)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class NoteCreateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=5000)


class TrackSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=32)
    code = serializers.CharField(max_length=32)


class ClarifySerializer(TrackSerializer):
    answer = serializers.CharField(max_length=1000)


class TrackMediaSerializer(TrackSerializer):
    kind = serializers.ChoiceField(choices=["image", "audio"])
