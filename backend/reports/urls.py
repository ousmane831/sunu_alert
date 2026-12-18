from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    # Public
    path("health/", views.HealthView.as_view(), name="health"),
    path("public/stats/", views.PublicStatsView.as_view(), name="public-stats"),
    path("reports/", views.ReportCreateView.as_view(), name="report-create"),
    path("reports/track/", views.TrackView.as_view(), name="report-track"),
    path("reports/track/media/", views.TrackMediaView.as_view(), name="report-track-media"),
    path("reports/clarify/", views.ClarifyView.as_view(), name="report-clarify"),
    # Authentification
    path("auth/token/", views.LoginView.as_view(), name="token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    # Administration
    path("admin/dashboard/", views.DashboardView.as_view(), name="admin-dashboard"),
    path("admin/reports/", views.AdminReportListView.as_view(), name="admin-reports"),
    path("admin/reports/<uuid:pk>/", views.AdminReportDetailView.as_view(), name="admin-report-detail"),
    path("admin/reports/<uuid:pk>/status/", views.AdminReportStatusView.as_view(), name="admin-report-status"),
    path("admin/reports/<uuid:pk>/note/", views.AdminReportNoteView.as_view(), name="admin-report-note"),
    path("admin/reports/<uuid:pk>/media/<str:kind>/", views.AdminReportMediaView.as_view(), name="admin-report-media"),
]
