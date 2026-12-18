"""
Crée quelques signalements de démonstration en passant par le vrai pipeline (mode DEMO).
Usage : python manage.py seed_demo
Les dossiers créés sont marqués ai_mode = "demo" et visibles comme tels dans l'interface.
"""
import io

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw

from reports.serializers import ReportCreateSerializer
from reports.services.pipeline import process_report

SAMPLES = [
    {"description": "Dépôt sauvage d'ordures devant le marché, ça sent très mauvais depuis plusieurs jours.",
     "location": "Pikine, marché Zinc", "category": "waste", "img": "ordures_marche"},
    {"description": "Grand nid de poule sur la route principale, plusieurs motos sont tombées.",
     "location": "Guédiawaye, route de Hamo", "category": "infrastructure"},
    {"description": "Eaux stagnantes dans la rue depuis la dernière pluie, les enfants jouent à côté.",
     "location": "Keur Massar", "category": "flooding", "img": "inondation_rue"},
    {"description": "Le lampadaire du carrefour ne fonctionne plus, la zone est très sombre la nuit.",
     "location": "Parcelles Assainies, unité 15", "category": "lighting"},
    {"description": "Canalisation bouchée devant l'école, l'eau usée déborde sur le trottoir.",
     "location": "Médina, rue 11", "category": "waste"},
]


def _image(name, color):
    buf = io.BytesIO()
    img = Image.new("RGB", (640, 420), color)
    ImageDraw.Draw(img).text((20, 20), "Photo de démonstration", fill=(255, 255, 255))
    img.save(buf, "JPEG")
    return SimpleUploadedFile(f"{name}.jpg", buf.getvalue(), content_type="image/jpeg")


class Command(BaseCommand):
    help = "Crée des signalements de démonstration (mode DEMO uniquement)."

    def handle(self, *args, **opts):
        if settings.AI_MODE != "demo":
            raise CommandError("seed_demo n'est autorisé qu'avec AI_MODE=demo.")
        for i, sample in enumerate(SAMPLES):
            data = {k: v for k, v in sample.items() if k != "img"}
            if sample.get("img"):
                data["image"] = _image(sample["img"], [(110, 90, 60), (60, 90, 120)][i % 2])
            s = ReportCreateSerializer(data=data)
            s.is_valid(raise_exception=True)
            report = process_report(s.save())
            self.stdout.write(f"  {report.reference}  {report.processing_status:<22} {report.detected_category}")
        self.stdout.write(self.style.SUCCESS(f"{len(SAMPLES)} signalements DEMO créés."))
