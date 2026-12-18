export const CATEGORIES = {
  waste: "Déchets et assainissement",
  infrastructure: "Routes et infrastructures",
  flooding: "Inondations et eaux stagnantes",
  lighting: "Éclairage public",
  other: "Autres problèmes",
};

export const SEVERITIES = { low: "Faible", medium: "Moyenne", high: "Haute", critical: "Critique" };

export const STATUSES = {
  new: "Nouveau",
  pending: "En attente",
  in_progress: "En cours",
  resolved: "Résolu",
  rejected: "Rejeté",
};

export const PROCESSING = {
  received: "Reçu",
  processing: "Analyse en cours",
  completed: "Analyse terminée",
  partial: "Analyse partielle",
  awaiting_clarification: "En attente de votre précision",
  failed: "Analyse non réalisée",
};

export const TRANSCRIPTION = {
  not_applicable: "Aucun message vocal",
  success: "Transcrit",
  unsupported_language: "Transcription non disponible : langue non prise en charge par Seamless M4T v2",
  unreliable: "Transcription non fiable",
  failed: "Échec de la transcription",
};

export const IMAGE_ASSESSMENT = {
  problem_visible: "Problème visible sur la photo",
  no_problem_visible: "Aucun problème visible sur la photo",
  unusable: "Photo inexploitable (floue, sombre ou trop serrée)",
  unrelated: "Photo sans lien avec un problème urbain",
};

export const AUDIO_LANG = { fr: "Français", wo: "Wolof", other: "Autre langue" };

export const TOOL_LABELS = {
  transcribe_audio: "Transcription audio",
  analyze_image: "Analyse de la photo",
  find_similar_reports: "Recherche de doublons",
  search_knowledge: "Recherche documentaire",
  check_consistency: "Cohérence texte / photo",
  request_clarification: "Question au citoyen",
  generate_report_sheet: "Génération de la fiche",
  muse_agent: "Agent Muse",
};

export const TOOL_ENGINE = {
  transcribe_audio: "Seamless M4T v2",
  analyze_image: "Muse Glimmer 30B",
  check_consistency: "Muse Glimmer 30B",
  find_similar_reports: "Django + PostgreSQL",
  search_knowledge: "PostgreSQL — sources vérifiées",
  request_clarification: "Django",
  generate_report_sheet: "Django (validation)",
  muse_agent: "Muse Glimmer 30B",
};

export const severityClass = (s) =>
  ({ low: "badge-soft-secondary", medium: "badge-soft-warning", high: "badge-soft-orange", critical: "badge-soft-danger" }[s] ||
  "badge-soft-secondary");

export const statusClass = (s) =>
  ({ new: "badge-soft-info", pending: "badge-soft-warning", in_progress: "badge-soft-primary", resolved: "badge-soft-success", rejected: "badge-soft-danger" }[s] ||
  "badge-soft-secondary");

export const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" }) : "—";
