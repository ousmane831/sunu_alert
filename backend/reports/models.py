import hashlib
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Category(models.TextChoices):
    WASTE = "waste", "Déchets et assainissement"
    INFRASTRUCTURE = "infrastructure", "Routes et infrastructures"
    FLOODING = "flooding", "Inondations et eaux stagnantes"
    LIGHTING = "lighting", "Éclairage public"
    OTHER = "other", "Autres problèmes"


class Severity(models.TextChoices):
    LOW = "low", "Faible"
    MEDIUM = "medium", "Moyenne"
    HIGH = "high", "Haute"
    CRITICAL = "critical", "Critique"


class ReportStatus(models.TextChoices):
    NEW = "new", "Nouveau"
    PENDING = "pending", "En attente"
    IN_PROGRESS = "in_progress", "En cours"
    RESOLVED = "resolved", "Résolu"
    REJECTED = "rejected", "Rejeté"


class ProcessingStatus(models.TextChoices):
    RECEIVED = "received", "Reçu"
    PROCESSING = "processing", "Analyse en cours"
    COMPLETED = "completed", "Analyse terminée"
    PARTIAL = "partial", "Analyse partielle"
    AWAITING_CLARIFICATION = "awaiting_clarification", "En attente de précision"
    FAILED = "failed", "Analyse échouée"


class AudioLanguage(models.TextChoices):
    FR = "fr", "Français"
    WO = "wo", "Wolof"
    OTHER = "other", "Autre langue"


class TranscriptionStatus(models.TextChoices):
    NOT_APPLICABLE = "not_applicable", "Sans audio"
    SUCCESS = "success", "Transcrit"
    UNSUPPORTED_LANGUAGE = "unsupported_language", "Langue non prise en charge"
    UNRELIABLE = "unreliable", "Transcription non fiable"
    FAILED = "failed", "Échec de transcription"


class ImageAssessment(models.TextChoices):
    PROBLEM_VISIBLE = "problem_visible", "Problème visible"
    NO_PROBLEM_VISIBLE = "no_problem_visible", "Aucun problème visible"
    UNUSABLE = "unusable", "Photo inexploitable"
    UNRELATED = "unrelated", "Photo sans lien"


def _build_path(prefix, filename):
    # Nom de fichier aléatoire : le nom d'origine n'est jamais réutilisé côté serveur,
    # mais un indice (mot-clé) est conservé pour le mode DEMO.
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    stem = filename.rsplit(".", 1)[0].lower()
    hint = "".join(c for c in stem if c.isalnum() or c in "_-")[:24]
    today = timezone.now()
    return f"{prefix}/{today:%Y/%m}/{uuid.uuid4().hex}_{hint}.{ext}"


def image_upload_path(instance, filename):
    return _build_path("images", filename)


def audio_upload_path(instance, filename):
    return _build_path("audio", filename)


def hash_tracking_code(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


def generate_reference() -> str:
    today = timezone.localdate()
    return f"SA-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"


def generate_tracking_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans caractères ambigus
    return "".join(secrets.choice(alphabet) for _ in range(10))


class Report(models.Model):
    # Identification
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=32, unique=True, db_index=True)
    tracking_code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Informations fournies par le citoyen
    description_originale = models.TextField(blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    category_selected = models.CharField(max_length=20, choices=Category.choices, null=True, blank=True)

    # Médias
    image = models.ImageField(upload_to=image_upload_path, null=True, blank=True)
    audio = models.FileField(upload_to=audio_upload_path, null=True, blank=True)
    audio_language = models.CharField(max_length=10, choices=AudioLanguage.choices, null=True, blank=True)

    # Résultats IA (propositions, jamais des décisions)
    transcription = models.TextField(null=True, blank=True)
    transcription_status = models.CharField(
        max_length=24, choices=TranscriptionStatus.choices, default=TranscriptionStatus.NOT_APPLICABLE
    )
    image_assessment = models.CharField(max_length=24, choices=ImageAssessment.choices, null=True, blank=True)
    detected_category = models.CharField(max_length=20, choices=Category.choices, null=True, blank=True)
    title_generated = models.CharField(max_length=255, null=True, blank=True)
    description_generated = models.TextField(null=True, blank=True)
    severity = models.CharField(max_length=10, choices=Severity.choices, null=True, blank=True)
    responsible_service = models.CharField(max_length=255, null=True, blank=True)
    recommendation = models.TextField(null=True, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    needs_human_review = models.BooleanField(default=False)
    review_reasons = models.JSONField(default=list, blank=True)
    ai_analysis = models.JSONField(null=True, blank=True)
    ai_mode = models.CharField(max_length=10, default="demo")
    ai_error = models.TextField(null=True, blank=True)

    # Agent
    agent_trace = models.JSONField(default=list, blank=True)
    agent_iterations = models.PositiveIntegerField(default=0)
    clarification_question = models.TextField(null=True, blank=True)
    clarification_answer = models.TextField(null=True, blank=True)
    possible_duplicate_of = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="possible_duplicates"
    )

    # Suivi administratif
    processing_status = models.CharField(
        max_length=24, choices=ProcessingStatus.choices, default=ProcessingStatus.RECEIVED
    )
    report_status = models.CharField(max_length=12, choices=ReportStatus.choices, default=ReportStatus.NEW)
    admin_note = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["report_status"]),
            models.Index(fields=["detected_category"]),
            models.Index(fields=["severity"]),
        ]

    def __str__(self):
        return self.reference

    @property
    def effective_category(self):
        return self.detected_category or self.category_selected

    def set_tracking_code(self) -> str:
        code = generate_tracking_code()
        self.tracking_code_hash = hash_tracking_code(code)
        return code

    def check_tracking_code(self, code: str) -> bool:
        return secrets.compare_digest(self.tracking_code_hash, hash_tracking_code(code or ""))

    def add_review_reason(self, reason: str):
        self.needs_human_review = True
        reasons = list(self.review_reasons or [])
        if reason not in reasons:
            reasons.append(reason)
        self.review_reasons = reasons

    def save(self, *args, **kwargs):
        if not self.reference:
            ref = generate_reference()
            while Report.objects.filter(reference=ref).exists():
                ref = generate_reference()
            self.reference = ref
        super().save(*args, **kwargs)


class ReportStatusHistory(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="status_history")
    old_status = models.CharField(max_length=12, choices=ReportStatus.choices)
    new_status = models.CharField(max_length=12, choices=ReportStatus.choices)
    changed_at = models.DateTimeField(auto_now_add=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    comment = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-changed_at"]


class AdminNote(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class KnowledgeEntry(models.Model):
    title = models.CharField(max_length=255)
    content = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, null=True, blank=True)
    territory = models.CharField(max_length=255)
    source_name = models.CharField(max_length=255)
    source_url = models.URLField(max_length=500)
    last_verified_at = models.DateField()
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title
