import { useEffect, useState } from "react";
import { AlertOctagon, AlertTriangle, Bot, FileAudio, Image as ImageIcon, Info, Languages, MapPin, Printer, ShieldAlert } from "lucide-react";
import AgentTimeline from "./AgentTimeline.jsx";
import { CategoryLabel, ModeBadge, SeverityBadge, StatusBadge } from "./Badges.jsx";
import { AUDIO_LANG, IMAGE_ASSESSMENT, PROCESSING, TRANSCRIPTION, formatDate } from "../utils/labels.js";

/** Fiche de signalement (citoyen). loadMedia(kind) -> Promise<objectURL> */
export default function ReportSheet({ report, loadMedia, children }) {
  const [imageUrl, setImageUrl] = useState(null);
  const [audioUrl, setAudioUrl] = useState(null);

  useEffect(() => {
    let urls = [];
    if (report.has_image && loadMedia) loadMedia("image").then((u) => { urls.push(u); setImageUrl(u); }).catch(() => {});
    if (report.has_audio && loadMedia) loadMedia("audio").then((u) => { urls.push(u); setAudioUrl(u); }).catch(() => {});
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [report.reference, report.has_image, report.has_audio]); // eslint-disable-line react-hooks/exhaustive-deps

  const analysed = Boolean(report.title_generated);
  const demo = report.ai_mode !== "real";

  return (
    <article className="report-sheet">
      <header className="sheet-header">
        <div>
          <div className="small text-uppercase opacity-75 fw-semibold">Fiche de signalement</div>
          <h2 className="h4 fw-bold mb-1">{report.title_generated || "Signalement enregistré"}</h2>
          <div className="small opacity-75">Réf. <strong>{report.reference}</strong> · {formatDate(report.created_at)}</div>
        </div>
        <div className="d-flex flex-column align-items-end gap-2">
          <ModeBadge mode={report.ai_mode} />
          <button className="btn btn-sm btn-light no-print" onClick={() => window.print()}><Printer size={14} className="me-1" />Imprimer</button>
        </div>
      </header>

      {demo && (
        <div className="alert alert-demo d-flex gap-2 small mb-0 rounded-0">
          <Info size={18} className="flex-shrink-0" />
          <div><strong>Mode DÉMONSTRATION.</strong> Les résultats « IA » de cette fiche sont simulés de façon déterministe :
            aucun audio n'a été transcrit par Seamless M4T v2 et aucune photo n'a été analysée par Muse Glimmer 30B.</div>
        </div>
      )}

      <div className="sheet-body">
        {report.immediate_danger && (
          <div className="alert alert-danger d-flex gap-2 align-items-start">
            <AlertOctagon className="flex-shrink-0" />
            <div><strong>Danger immédiat possible.</strong> Priorité critique proposée par l'analyse, à valider par un agent.
              SUNU ALERT n'alerte pas les secours : en cas d'urgence, contactez directement les services d'urgence.</div>
          </div>
        )}
        {report.ai_error && (
          <div className="alert alert-warning d-flex gap-2 small"><AlertTriangle size={18} className="flex-shrink-0" />
            <div><strong>L'analyse IA n'a pas pu être réalisée entièrement.</strong> {report.ai_error} Votre signalement est bien conservé.</div></div>
        )}

        <div className="row g-3 mb-3">
          <Field label="État du traitement"><span className="fw-semibold">{PROCESSING[report.processing_status]}</span></Field>
          <Field label="Statut du dossier"><StatusBadge value={report.report_status} /></Field>
          <Field label="Localisation"><MapPin size={14} className="me-1 text-brand-red" />{report.location || <span className="text-muted">Non précisée</span>}</Field>
          <Field label="Vérification humaine">{report.needs_human_review ? <span className="badge badge-soft-orange">Requise</span> : <span className="badge badge-soft-success">Non requise</span>}</Field>
        </div>

        {children}

        <div className="row g-4">
          <div className="col-lg-6">
            <h3 className="sheet-section">Ce que vous avez transmis</h3>
            {report.description_originale ? <blockquote className="citizen-quote">{report.description_originale}</blockquote>
              : <p className="small text-muted">Aucune description écrite.</p>}
            {report.has_image && (
              <div className="mb-3">
                <div className="small fw-semibold mb-1"><ImageIcon size={14} className="me-1" />Photographie</div>
                {imageUrl ? <img src={imageUrl} alt="Photographie du signalement" className="sheet-photo" /> : <div className="sheet-photo placeholder-glow"><span className="placeholder w-100 h-100" /></div>}
                {report.image_assessment && <div className={`badge mt-2 ${report.image_assessment === "problem_visible" ? "badge-soft-success" : "badge-soft-orange"}`}>{IMAGE_ASSESSMENT[report.image_assessment]}{demo ? " (simulé)" : ""}</div>}
              </div>
            )}
            {report.has_audio && (
              <div className="mb-3">
                <div className="small fw-semibold mb-1"><FileAudio size={14} className="me-1" />Message vocal ({AUDIO_LANG[report.audio_language] || "—"})</div>
                {audioUrl && <audio controls src={audioUrl} className="w-100" />}
                <div className={`badge mt-2 ${report.transcription_status === "success" ? "badge-soft-success" : "badge-soft-orange"}`}>
                  {report.audio_language === "wo" && report.transcription_status === "unsupported_language"
                    ? "Transcription non disponible : wolof non pris en charge"
                    : TRANSCRIPTION[report.transcription_status]}
                </div>
                {report.transcription && (
                  <div className="mt-2">
                    <div className="small text-muted">Transcription {demo ? "(SIMULÉE — DEMO)" : "(Seamless M4T v2)"}{report.transcription_status === "unreliable" ? " — non fiable, non utilisée pour le classement" : ""}</div>
                    <blockquote className={`citizen-quote ${report.transcription_status === "unreliable" ? "unreliable" : ""}`}>{report.transcription}</blockquote>
                  </div>
                )}
              </div>
            )}
            {report.clarification_question && (
              <div className="small mb-2"><span className="text-muted">Question de l'agent :</span> {report.clarification_question}
                {report.clarification_answer && <div><span className="text-muted">Votre réponse :</span> {report.clarification_answer}</div>}</div>
            )}
          </div>

          <div className="col-lg-6">
            <h3 className="sheet-section"><Bot size={16} className="me-1" />Proposition de l'IA {demo && <span className="badge badge-demo ms-1">DEMO</span>}</h3>
            {analysed ? (
              <dl className="sheet-dl">
                <dt>Catégorie identifiée</dt><dd><CategoryLabel value={report.detected_category} /></dd>
                <dt>Priorité proposée</dt><dd><SeverityBadge value={report.severity} /></dd>
                <dt>Description générée</dt><dd>{report.description_generated}</dd>
                <dt>Service suggéré</dt><dd>{report.responsible_service || "—"}</dd>
                <dt>Recommandation</dt><dd>{report.recommendation || "—"}</dd>
                <dt>Confiance</dt><dd>{report.confidence != null ? `${Math.round(report.confidence * 100)} %` : "—"}
                  {report.language_unverified && <span className="badge badge-soft-orange ms-2"><Languages size={12} className="me-1" />Langue non vérifiée</span>}</dd>
              </dl>
            ) : (
              <p className="small text-muted">Aucune fiche n'a encore été générée pour ce signalement{report.processing_status === "awaiting_clarification" ? " : l'agent attend votre précision." : "."}</p>
            )}
            {report.needs_human_review && report.review_reasons?.length > 0 && (
              <div className="review-box">
                <div className="fw-semibold small mb-1"><ShieldAlert size={14} className="me-1" />Vérification humaine demandée</div>
                <ul className="small mb-0 ps-3">{report.review_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
              </div>
            )}
            <p className="small text-muted mt-3 mb-0">Ces éléments sont des propositions générées automatiquement. Ils ne constituent pas une décision administrative.</p>
          </div>
        </div>

        <h3 className="sheet-section mt-4">Raisonnement de l'agent</h3>
        <AgentTimeline trace={report.agent_trace} iterations={report.agent_iterations} />
      </div>
    </article>
  );
}

function Field({ label, children }) {
  return (
    <div className="col-6 col-md-3">
      <div className="sheet-field"><div className="small text-muted">{label}</div><div>{children}</div></div>
    </div>
  );
}
