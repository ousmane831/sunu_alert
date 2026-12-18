from django.contrib import admin

from .models import AdminNote, Report, ReportStatusHistory


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("reference", "created_at", "detected_category", "severity", "report_status",
                    "processing_status", "needs_human_review", "ai_mode")
    list_filter = ("report_status", "processing_status", "detected_category", "severity", "needs_human_review")
    search_fields = ("reference", "location")
    readonly_fields = ("id", "reference", "tracking_code_hash", "created_at", "updated_at", "agent_trace", "ai_analysis")


admin.site.register(ReportStatusHistory)
admin.site.register(AdminNote)
