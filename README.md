# SUNU ALERT

> « Un problème signalé, un quartier amélioré. »

Plateforme CivicTech de signalement citoyen pour le Sénégal. Un citoyen décrit un problème (photo, message vocal ou texte) ; un **agent de qualification** dont le cerveau est **Muse Glimmer 30B (Meta)** choisit lui‑même ses outils (transcription **Seamless M4T v2 (Meta)**, analyse de photo, cohérence, doublons, question au citoyen) et produit une fiche structurée. Les administrateurs valident, corrigent et suivent les dossiers dans un tableau de bord.

SUNU ALERT est un outil de signalement et d'aide à la qualification. **Ce n'est pas une plateforme officielle** et les dossiers ne sont transmis automatiquement à aucune administration.

## Guide d'évaluation pour le jury

| Axe | Points d'entrée dans le dépôt | Ce qu'on peut vérifier |
|---|---|---|
| Backend | `backend/reports/models.py`, `views.py`, `services/agent.py`, `services/tools.py` | API Django, pipeline agent piloté par les outils, garde-fous et tests (`python manage.py test reports`). |
| Frontend | `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/api/` | Parcours citoyen, suivi sécurisé, espace administrateur et build (`npm run build`). |
| RAG | `backend/reports/services/rag.py`, `backend/reports/services/tools.py`, `backend/reports/models.py` | Recherche plein texte PostgreSQL appelée comme outil par Muse ; sources consultées visibles dans le détail administrateur. |

**Périmètre RAG actuel :** une seule entrée active, issue de la page officielle de l'ONAS et ajoutée par la migration `backend/reports/migrations/0002_knowledgeentry.py`. Le document Word à la racine est un dossier de recherche, pas une source importée automatiquement ; les affirmations dont le périmètre ou les sources restent à vérifier ne sont pas indexées. La recherche est plein texte PostgreSQL (pas FAISS ni recherche vectorielle).

Pour tester la récupération sans appel externe : `cd backend` puis `python manage.py test reports.tests.AgentScenarioTests.test_search_knowledge_returns_verified_source_and_records_reference`. Pour le parcours complet, configurer PostgreSQL et l'endpoint Muse, appliquer `python manage.py migrate`, puis lancer l'application en mode REAL et consulter un dossier dans l'espace administrateur.

| Couche | Technologies |
|---|---|
| Frontend | React 18, Vite, React Router, Axios, Bootstrap 5, Lucide, Recharts |
| Backend | Django 5.2, Django REST Framework, Simple JWT, CORS Headers, Pillow, Requests, python‑dotenv |
| Base de données | PostgreSQL (`sunu_alert_db`) via psycopg |
| IA | **Uniquement Meta** : Seamless M4T v2, Muse Glimmer 30B (+ mode DEMO clairement marqué) |

---

## Identité visuelle

Couleurs reprises du logo (`frontend/src/assets/logo-full.png`, `logo-mark.png`) : bleu nuit `#021A3E` (structure, texte), rouge alerte `#E30613` (actions principales, urgence), vert `#02622A` et jaune `#FDD011` (accents, bande tricolore). Toutes les variables sont en tête de `frontend/src/styles/global.css`.

Interface testée de 320 px à 1920 px de large (téléphone, tablette, ordinateur, grand écran) : menu repliable, tableau des signalements affiché en cartes sur mobile, graphiques adaptés.

**Prise de photo directe** : bouton « Prendre une photo » dans le formulaire. Sur `localhost` ou en HTTPS, aperçu caméra dans la page (choix caméra avant/arrière). Sur un téléphone connecté en HTTP au réseau local, le navigateur interdit l'accès direct à la caméra : l'appareil photo natif du téléphone s'ouvre à la place. Les photos lourdes ou au format HEIC (iPhone) sont converties en JPEG et réduites avant l'envoi.

Pour tester sur un téléphone du même Wi‑Fi : `npm run dev -- --host`, puis ajouter l'adresse IP du PC dans `CORS_ALLOWED_ORIGINS` et `DJANGO_ALLOWED_HOSTS`, et lancer Django avec `python manage.py runserver 0.0.0.0:8000` (en adaptant `VITE_API_URL`).

## 1. Prérequis (Windows)

- **Python 3.11+** : https://www.python.org/downloads/ (cocher « Add python.exe to PATH »)
- **Node.js 20 LTS+** : https://nodejs.org/
- **PostgreSQL 14+** (installer PostgreSQL et pgAdmin sous Windows).

Vérifier :

```powershell
python --version
node --version
psql --version
```

## 2. Créer la base PostgreSQL

```powershell
psql -U postgres
```

```sql
CREATE DATABASE sunu_alert_db;
-- Optionnel mais conseillé : créer un utilisateur dédié
CREATE USER sunu WITH PASSWORD 'choisissez-un-mot-de-passe';
ALTER DATABASE sunu_alert_db OWNER TO sunu;
GRANT ALL PRIVILEGES ON DATABASE sunu_alert_db TO sunu;
```

## 3. Backend Django

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Éditer `backend\.env` : `DB_USER`, `DB_PASSWORD`, `DJANGO_SECRET_KEY` (le fichier `.env` n'est jamais versionné).

```powershell
python manage.py migrate
python manage.py createsuperuser          # compte administrateur (is_staff)
python manage.py runserver 127.0.0.1:8000
```

Vérification : http://127.0.0.1:8000/api/health/ → `"database": "ok"`.

Commandes de **développement** uniquement :

```powershell
python manage.py create_demo_admin --username admin --password "UnMotDePasseFort!"   # refusé si DEBUG=False
python manage.py seed_demo                                                         # 5 dossiers DEMO via le vrai pipeline
```

## 4. Frontend React

Dans un second terminal :

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

- Site citoyen : http://localhost:5173/
- Connexion admin : http://localhost:5173/admin/login
- Dashboard : http://localhost:5173/admin/dashboard

## 5. Tests

```powershell
cd backend
python manage.py test reports
```

33 tests (API publiques, sécurité, scénarios de l'agent en DEMO, boucle REAL et plateforme unifiée simulées par `unittest.mock` — appel d'outils natif, repli JSON, détection des modèles, envoi audio WAV, permissions admin et recherche documentaire).

---

## Architecture

```
SUNU_ALERT/
├── backend/
│   ├── config/            settings (tout via .env), urls
│   └── reports/
│       ├── models.py      Report, ReportStatusHistory, AdminNote, KnowledgeEntry
│       ├── serializers.py views.py urls.py permissions.py tests.py
│       ├── management/commands/  seed_demo, create_demo_admin
│       └── services/
│           ├── agent.py            boucle de l'agent (REAL : Muse choisit ; DEMO : planificateur déterministe)
│           ├── tools.py            7 outils (schémas JSON + fonctions) + garde-fous
│           ├── seamless_service.py Seamless M4T v2 (voix → texte)
│           ├── muse_service.py     Muse Glimmer 30B (chat + tool calling + vision)
│           ├── pipeline.py         process_report / reprise après clarification
│           ├── validators.py       fichiers (Pillow, signatures audio) + JSON de l'IA
│           └── demo_service.py     résultats simulés, marqués DEMO
└── frontend/src/
    ├── api/ (axios.js, reports.js, admin.js)   components/   pages/   styles/global.css   utils/
```

### Agent de qualification

| Outil | Moteur |
|---|---|
| `transcribe_audio` | Seamless M4T v2 (Meta) |
| `analyze_image` | Muse Glimmer 30B, vision (Meta) |
| `check_consistency` | Muse Glimmer 30B (Meta) |
| `find_similar_reports` | Django + PostgreSQL (7 jours, même catégorie, même lieu) |
| `search_knowledge` | Recherche plein texte PostgreSQL dans les sources vérifiées |
| `request_clarification` | Django (1 question max) |
| `generate_report_sheet` | Django (validation du JSON de Muse + garde-fous) |

Limites : 6 appels d'outils par exécution, 90 s au total. Chaque étape est tracée dans `agent_trace` (outil, raison, statut, durée, mode `real`/`demo`) et affichée dans « Raisonnement de l'agent ».

La base documentaire démarre avec une seule référence active : la page officielle de l'ONAS sur ses missions. Les compétences UCG/SONAGED, la voirie et l'éclairage restent hors recherche tant que leurs sources et leur périmètre ne sont pas validés. Les références effectivement consultées sont visibles dans le détail administrateur. Les autres entrées documentaires sont inactives par défaut.

Garde-fous appliqués par Django quel que soit le modèle :
- **Localisation jamais inventée** : acceptée seulement si déclarée, donnée en réponse à la question, ou présente mot pour mot dans le texte/transcription ; sinon question au citoyen.
- **Wolof** : un audio déclaré wolof/autre n'est **pas** envoyé à Seamless ; `transcription_status = unsupported_language`, audio conservé, revue humaine « Audio à écouter par un agent parlant wolof ». Un texte écrit en wolof → « langue non vérifiée », confiance plafonnée à 0,5.
- **Transcription incohérente** → `unreliable`, conservée mais non utilisée pour classer.
- **Photo sans problème** : seule → pas de fiche, question au citoyen ; avec un texte → fiche + revue humaine. Photo sans lien → ignorée + revue. L'IA ne rejette jamais.
- **Danger immédiat** → priorité `critical` proposée + revue humaine ; aucune prétention d'alerter les secours.
- **Doublon** → `possible_duplicate_of` proposé, jamais fusionné.
- Confiance < 0,6, incohérence, échec d'un outil → `needs_human_review = true`.
- Échec en mode REAL : erreur tracée, dossier conservé, statut `partial`/`failed`, **jamais de résultat simulé**.

## API

| Méthode | Route | Accès |
|---|---|---|
| GET | `/api/health/` | public |
| GET | `/api/public/stats/` | public |
| POST | `/api/reports/` (multipart : description, category, location, image, audio, audio_language) | public, limité 20/h |
| POST (ou GET) | `/api/reports/track/` (reference, code) | public, limité |
| POST | `/api/reports/track/media/` (reference, code, kind) | public, limité |
| POST | `/api/reports/clarify/` (reference, code, answer) | public, limité |
| POST | `/api/auth/token/`, `/api/auth/token/refresh/` | JWT |
| GET | `/api/auth/me/` | admin |
| GET | `/api/admin/dashboard/` | admin |
| GET | `/api/admin/reports/?category=&severity=&report_status=&search=&date=YYYY-MM-DD&needs_review=1` | admin |
| GET | `/api/admin/reports/{id}/` | admin |
| PATCH | `/api/admin/reports/{id}/status/` | admin |
| POST | `/api/admin/reports/{id}/note/` | admin |
| GET | `/api/admin/reports/{id}/media/{image|audio}/` | admin |

Le suivi par POST est conseillé (le code ne figure pas dans l'URL ni dans les journaux) ; GET est conservé pour respecter le cahier des charges.

## Sécurité

JWT (Simple JWT) + permission `IsStaffAdmin` sur toutes les routes admin ; code de suivi de 10 caractères aléatoires, **stocké uniquement haché (SHA‑256)**, comparaison à temps constant ; limitation de débit (soumission, suivi, connexion) ; CORS limité aux origines de `.env` ; images vérifiées par Pillow (JPEG/PNG/WebP, 10 Mo), audio vérifié par signature binaire (WAV/MP3/M4A/WebM, 20 Mo) ; noms de fichiers aléatoires ; **médias jamais servis publiquement** (uniquement via vues authentifiées ou référence + code) ; clés IA uniquement côté serveur ; aucune clé ni code de suivi dans la trace ou les journaux ; JSON de l'IA validé avant enregistrement ; jetons JWT en `sessionStorage`, aucun mot de passe stocké côté frontend.

---

## Mode DEMO vs mode REAL

`AI_MODE=demo` (défaut) : aucun modèle n'est appelé. Les résultats sont **déterministes et marqués DEMO** partout (badges, bandeau, trace) :
- transcription : texte d'exemple (scénario du jury) — un nom de fichier contenant `inond`, `route`, `lampa` choisit un autre exemple, `bruit` simule une transcription non fiable ;
- photo : non analysée ; le nom du fichier pilote la simulation (`propre` → aucun problème visible, `flou` → inexploitable, `selfie` → sans lien, `cable`/`danger` → danger immédiat) ;
- classification : mots-clés français.

`AI_MODE=real` : appels réels. Si une URL, un identifiant ou la clé manque, le dossier est enregistré, marqué `failed` avec une **erreur de configuration explicite**, et aucune simulation n'est substituée.

**État du endpoint testé le 18 décembre 2026 :** `ai_check` détecte `muse-glimmer` (texte, outils et vision testés), mais ne détecte pas Seamless M4T v2. Les signalements textuels et photo peuvent être testés en REAL ; la transcription audio automatique attend un endpoint qui expose également Seamless.

### Connexion aux vrais modèles (plateforme unique des organisateurs)

Les deux modèles sont hébergés derrière **une seule URL compatible OpenAI**. D'après sa documentation publique (`/openapi.json`), le serveur expose `/v1/models`, `/v1/chat/completions` (avec `tools` et `tool_choice`) mais **aucune route `/v1/audio/transcriptions`** : l'audio est donc envoyé à Seamless dans `/v1/chat/completions`, au format WAV base64 (`input_audio`). Les enregistrements WebM/M4A du navigateur sont convertis en WAV mono 16 kHz par ffmpeg (paquet `imageio-ffmpeg`, inclus dans `requirements.txt`).

1. Dans `backend\.env` :
   ```
   AI_MODE=real
   AI_BASE_URL=https://<votre-endpoint>/v1
   AI_PLATFORM_API_KEY=<clé fournie>
   ```
2. Lancer le diagnostic (n'affiche jamais la clé) :
   ```powershell
   python manage.py ai_check                      # modèles, Muse texte, appel d'outils, vision
   python manage.py ai_check --audio mon_message.wav   # + transcription Seamless (enregistrement en français)
   ```
3. Si la détection automatique échoue (aucun nom contenant « glimmer »/« muse » ou « seamless »/« m4t », ou plusieurs candidats), copier les identifiants exacts affichés par `ai_check` dans `MUSE_MODEL_ID` et `SEAMLESS_MODEL_ID`. Aucun modèle d'un autre fournisseur n'est jamais choisi : si Seamless est introuvable, la transcription échoue avec un message explicite et le dossier part en revue humaine.
4. Appel d'outils : `MUSE_TOOL_MODE=auto` utilise le tool calling natif ; si le serveur le refuse (option `--enable-auto-tool-choice` non activée), l'agent bascule automatiquement sur un protocole JSON où Muse choisit toujours ses outils. Le protocole utilisé est affiché par `ai_check`.
5. Si Seamless est servi par `/audio/transcriptions` plutôt que par le chat : `SEAMLESS_REQUEST_MODE=transcriptions`.

Le code d'accès est isolé dans `reports/services/platform.py`, `seamless_service.py` et `muse_service.py`.

Si une version de Seamless prenant en charge le wolof est fournie : la tester avec un véritable enregistrement wolof et documenter le résultat ici avant d'ajouter `wo` à `SUPPORTED_SOURCE_LANGUAGES`.

Interdits respectés : aucun autre fournisseur d'IA (OpenAI, Google, Anthropic, Mistral, Whisper, Tesseract…) dans le code, `requirements.txt` ou `package.json` ; SAM 3 et Llama Guard 4 non intégrés.

---

## Scénario de démonstration (jury)

1. `AI_MODE=demo`, `python manage.py seed_demo` pour avoir un dashboard non vide.
2. Ouvrir http://localhost:5173 → « Signaler un problème ».
3. Ajouter une photo d'ordures et enregistrer (ou importer) un message vocal en français ; **laisser la localisation vide**.
4. Envoyer → l'agent : `transcribe_audio` → `analyze_image` → `check_consistency` → `request_clarification` « Où se trouve exactement ce problème ? ».
5. Répondre « Pikine, devant l'école élémentaire du quartier » → `find_similar_reports` → `generate_report_sheet` : Déchets et assainissement, priorité **Haute** (école), service suggéré à confirmer.
6. Montrer la timeline « Raisonnement de l'agent » et les badges DEMO.
7. Se connecter à l'espace admin, retrouver le dossier, changer le statut en « En cours », ajouter une note : l'historique et les statistiques se mettent à jour.
8. Bonus : refaire avec un audio déclaré **Wolof** (audio conservé, non transcrit, revue humaine) ; ou une photo nommée `rue_propre.jpg` seule (pas de fiche inventée).

En mode DEMO, dire explicitement au jury que les résultats IA sont simulés ; en mode REAL, la trace affiche `REAL` étape par étape.
