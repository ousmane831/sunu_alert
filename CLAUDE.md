# CLAUDE.md — SUNU ALERT

Contexte pour les assistants de code travaillant sur ce dépôt.

- Backend : `backend/` (Django 5.2 + DRF + PostgreSQL). Frontend : `frontend/` (React + Vite). Interfaces en français.
- IA : **uniquement des modèles Meta** (Seamless M4T v2, Muse Glimmer 30B). N'ajouter aucun autre fournisseur, ni en repli.
- La qualification est pilotée par l'agent (`reports/services/agent.py`, outils dans `tools.py`). Ne pas recoder une chaîne fixe.
- Les garde-fous (localisation non inventée, wolof, photo sans problème, doublons, revue humaine) vivent dans `tools.py` et s'appliquent en DEMO comme en REAL.
- Mode DEMO : résultats déterministes, toujours marqués `demo`. En mode REAL, ne jamais substituer de simulation à une erreur.
- Plateforme IA unique compatible OpenAI (`AI_BASE_URL`) : client dans `services/platform.py` ; diagnostic `python manage.py ai_check`.
- Tests : `cd backend && python manage.py test reports` (PostgreSQL requis). Build : `cd frontend && npm run build`.
- Ne jamais committer `.env`, ni stocker un code de suivi en clair.
