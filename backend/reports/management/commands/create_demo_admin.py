"""
Crée un compte administrateur de DÉVELOPPEMENT.
Usage : python manage.py create_demo_admin --username admin --password "MotDePasseFort!"
À ne jamais utiliser en production : préférez `python manage.py createsuperuser`.
"""
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crée (ou met à jour) un administrateur de développement."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="admin")
        parser.add_argument("--password", required=True)

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("Commande réservée au développement (DJANGO_DEBUG=True).")
        user, created = User.objects.get_or_create(username=opts["username"])
        user.is_staff = True
        user.is_superuser = True
        user.set_password(opts["password"])
        user.save()
        self.stdout.write(self.style.SUCCESS(("Créé" if created else "Mis à jour") + f" : {user.username}"))
