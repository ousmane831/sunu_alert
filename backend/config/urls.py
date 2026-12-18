from django.contrib import admin
from django.urls import include, path

# Les médias ne sont PAS servis publiquement : uniquement via les vues protégées de l'API.
urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include("reports.urls")),
]
