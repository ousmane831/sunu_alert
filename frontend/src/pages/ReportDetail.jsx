import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertOctagon, ArrowLeft, Bot, Copy, FileAudio, Image as ImageIcon, MapPin, MessageSquarePlus, Save, ShieldAlert, UserCheck } from "lucide-react";
import AdminLayout from "../components/AdminLayout.jsx";
import AgentTimeline from "../components/AgentTimeline.jsx";
import LoadingState from "../components/LoadingState.jsx";
import { CategoryLabel, ModeBadge, SeverityBadge, StatusBadge } from "../components/Badges.jsx";
import { addNote, fetchAdminMedia, getReport, updateStatus } from "../api/admin.js";
import { errorMessage } from "../api/axios.js";
import { AUDIO_LANG, CATEGORIES, IMAGE_ASSESSMENT, PROCESSING, STATUSES, TRANSCRIPTION, formatDate } from "../utils/labels.js";

export default function ReportDetail() {
  const { id } = useParams();
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [imageUrl, setImageUrl] = useState(null);
  const [audioUrl, setAudioUrl] = useState(null);
  const [newStatus, setNewStatus] = useState("");
  const [comment, setComment] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [flash, setFlash] = useState("");

  useEffect(() => {
    let urls = [];
    getReport(id).then((r) => {
      setReport(r); setNewStatus(r.report_status);
      if (r.has_image) fetchAdminMedia(id, "image").then((u) => { urls.push(u); setImageUrl(u); }).catch(() => {});
      if (r.has_audio) fetchAdminMedia(id, "audio").then((u) => { urls.push(u); setAudioUrl(u); }).catch(() => {});
    }).catch((e) => setError(errorMessage(e, "Dossier introuvable.")));
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [id]);

  const notify = (m) => { setFlash(m); setTimeout(() => setFlash(""), 2500); };

  async function saveStatus(e) {
    e.preventDefault();
    setSaving(true); setError("");
    try { setReport(await updateStatus(id, newStatus, comment)); setComment(""); notify("Statut enregistré."); }
    catch (err) { setError(errorMessage(err)); } finally { setSaving(false); }
  }
  async function saveNote(e) {
    e.preventDefault();
    if (!note.trim()) return;
    setSaving(true); setError("");
    try { await addNote(id, note.trim()); setNote(""); setReport(await getReport(id)); notify("Note ajoutée."); }
    catch (err) { setError(errorMessage(err)); } finally { setSaving(false); }
  }

  if (!report) return <AdminLayout>{error ? <div className="alert alert-danger">{error}</div> : <LoadingState />}</AdminLayout>;
  const a = report.ai_analysis || {};
  const demo = report.ai_mode !== "real";

  return (
    <AdminLayout>
      <Link to="/admin/dashboard" className="small text-decoration-none d-inline-flex align-items-center mb-3"><ArrowLeft size={14} className="me-1" />Retour au tableau de bord</Link>
      <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3">
        <div>
          <div className="d-flex align-items-center gap-2 mb-1"><h1 className="h4 fw-bold mb-0">{report.reference}</h1><ModeBadge mode={report.ai_mode} /><StatusBadge value={report.report_status} /></div>
          <div className="small text-muted">Créé le {formatDate(report.created_at)} · Mis à jour le {formatDate(report.updated_at)} · {PROCESSING[report.processing_status]}</div>
        </div>
      </div>
      {flash && <div className="alert alert-success py-2 small">{flash}</div>}
      {error && <div className="alert alert-danger py-2 small">{error}</div>}
      {report.immediate_danger && <div className="alert alert-danger d-flex gap-2"><AlertOctagon className="flex-shrink-0" /><div><strong>Danger immédiat possible</strong> d'après l'analyse : priorité critique proposée, à confirmer.</div></div>}
      {report.possible_duplicate_of && (
        <div className="alert alert-warning small d-flex gap-2 align-items-center"><Copy size={16} />Doublon possible de
          <Link to={`/admin/reports/${report.possible_duplicate_of.id}`} className="fw-semibold">{report.possible_duplicate_of.reference}</Link> — aucune fusion automatique, à vous de décider.</div>
      )}

      <div className="row g-3">
        <div className="col-xl-7">
          <section className="card-sunu p-4 mb-3">
            <h2 className="h6 fw-bold mb-3">Informations transmises par le citoyen</h2>
            <dl className="sheet-dl">
              <dt>Description</dt><dd>{report.description_originale || <span className="text-muted">Aucune</span>}</dd>
              <dt>Localisation</dt><dd><MapPin size={14} className="me-1 text-brand-red" />{report.location || <span className="text-muted">Non précisée</span>}</dd>
              <dt>Catégorie choisie</dt><dd>{report.category_selected ? CATEGORIES[report.category_selected] : <span className="text-muted">Aucune</span>}</dd>
              {report.clarification_question && <><dt>Question de l'agent</dt><dd>{report.clarification_question}<div className="small"><span className="text-muted">Réponse :</span> {report.clarification_answer || <em className="text-muted">pas encore de réponse</em>}</div></dd></>}
            </dl>
            <div className="row g-3">
              {report.has_image && (
                <div className="col-md-6">
                  <div className="small fw-semibold mb-1"><ImageIcon size={14} className="me-1" />Photographie</div>
                  {imageUrl ? <a href={imageUrl} target="_blank" rel="noreferrer"><img src={imageUrl} className="sheet-photo" alt="Photographie" /></a> : <div className="sheet-photo bg-light" />}
                  {report.image_assessment && <div className="badge badge-soft-secondary mt-2">{IMAGE_ASSESSMENT[report.image_assessment]}{demo ? " (simulé)" : ""}</div>}
                </div>
              )}
              {report.has_audio && (
                <div className="col-md-6">
                  <div className="small fw-semibold mb-1"><FileAudio size={14} className="me-1" />Message vocal · {AUDIO_LANG[report.audio_language]}</div>
                  {audioUrl && <audio controls src={audioUrl} className="w-100" />}
                  <div className={`badge mt-2 ${report.transcription_status === "success" ? "badge-soft-success" : "badge-soft-orange"}`}>{TRANSCRIPTION[report.transcription_status]}</div>
                  {report.transcription && <blockquote className={`citizen-quote mt-2 ${report.transcription_status === "unreliable" ? "unreliable" : ""}`}>
                    <div className="small text-muted">{demo ? "Transcription SIMULÉE (DEMO)" : "Transcription Seamless M4T v2"}</div>{report.transcription}</blockquote>}
                </div>
              )}
            </div>
          </section>

          <section className="card-sunu p-4 mb-3 ai-section">
            <h2 className="h6 fw-bold mb-1"><Bot size={16} className="me-1" />Proposition de l'IA {demo && <span className="badge badge-demo ms-1">DEMO — résultats simulés</span>}</h2>
            <p className="small text-muted">Analyse générée {demo ? "par le mode démonstration (aucun modèle appelé)" : "par Muse Glimmer 30B"}. Ce ne sont que des propositions.</p>
            {report.ai_error && <div className="alert alert-warning small py-2">Erreur IA : {report.ai_error}</div>}
            {report.title_generated ? (
              <dl className="sheet-dl">
                <dt>Titre</dt><dd className="fw-semibold">{report.title_generated}</dd>
                <dt>Catégorie</dt><dd><CategoryLabel value={report.detected_category} /></dd>
                <dt>Priorité</dt><dd><SeverityBadge value={report.severity} /></dd>
                <dt>Description</dt><dd>{report.description_generated}</dd>
                <dt>Service suggéré</dt><dd>{report.responsible_service}</dd>
                <dt>Recommandation</dt><dd>{report.recommendation}</dd>
                <dt>Confiance</dt><dd>{report.confidence != null ? `${Math.round(report.confidence * 100)} %` : "—"}</dd>
                {a.image?.summary && <><dt>Analyse photo</dt><dd>{a.image.summary}</dd></>}
                {a.consistency && <><dt>Cohérence</dt><dd>{a.consistency.consistent ? "Cohérent" : "Incohérence"} — {a.consistency.explanation}</dd></>}
              </dl>
            ) : <p className="small text-muted mb-0">Aucune fiche générée.</p>}
            {a.knowledge_references?.length > 0 && (
              <div className="review-box mt-3">
                <div className="fw-semibold small mb-1">Sources documentaires consultées</div>
                <ul className="small mb-0 ps-3">
                  {a.knowledge_references.map((source) => (
                    <li key={source.entry_id}>
                      <a href={source.source_url} target="_blank" rel="noreferrer">{source.source_name}</a>
                      {" — "}{source.title} · {source.territory} · vérifiée le {source.last_verified_at}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {report.review_reasons?.length > 0 && (
              <div className="review-box mt-2"><div className="fw-semibold small mb-1"><ShieldAlert size={14} className="me-1" />Motifs de vérification humaine</div>
                <ul className="small mb-0 ps-3">{report.review_reasons.map((r) => <li key={r}>{r}</li>)}</ul></div>
            )}
          </section>

          <section className="card-sunu p-4">
            <h2 className="h6 fw-bold mb-3">Raisonnement de l'agent</h2>
            <AgentTimeline trace={report.agent_trace} iterations={report.agent_iterations} />
          </section>
        </div>

        <div className="col-xl-5">
          <section className="card-sunu p-4 mb-3 admin-decision">
            <h2 className="h6 fw-bold mb-1"><UserCheck size={16} className="me-1" />Décision de l'administrateur</h2>
            <p className="small text-muted">Seul un administrateur peut valider, rejeter ou clôturer un dossier.</p>
            <form onSubmit={saveStatus}>
              <label className="form-label small fw-semibold" htmlFor="st">Statut</label>
              <select id="st" className="form-select mb-2" value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
                {Object.entries(STATUSES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
              <input className="form-control form-control-sm mb-2" placeholder="Commentaire (facultatif)" maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} />
              <button className="btn btn-sunu btn-sm w-100" disabled={saving || newStatus === report.report_status}><Save size={14} className="me-1" />Enregistrer le statut</button>
            </form>
          </section>

          <section className="card-sunu p-4 mb-3">
            <h2 className="h6 fw-bold mb-3">Notes administratives</h2>
            <form onSubmit={saveNote} className="mb-3">
              <textarea className="form-control form-control-sm mb-2" rows={3} maxLength={5000} placeholder="Ajouter une note interne…" value={note} onChange={(e) => setNote(e.target.value)} />
              <button className="btn btn-outline-sunu btn-sm w-100" disabled={saving || !note.trim()}><MessageSquarePlus size={14} className="me-1" />Ajouter la note</button>
            </form>
            {report.notes?.length ? report.notes.map((n) => (
              <div key={n.id} className="note-item"><div className="small">{n.content}</div><div className="small text-muted">{n.author} · {formatDate(n.created_at)}</div></div>
            )) : <p className="small text-muted mb-0">Aucune note.</p>}
          </section>

          <section className="card-sunu p-4 mb-3">
            <h2 className="h6 fw-bold mb-3">Historique des statuts</h2>
            {report.status_history?.length ? (
              <ul className="list-unstyled small mb-0">{report.status_history.map((h, i) => (
                <li key={i} className="mb-2"><StatusBadge value={h.old_status} /> → <StatusBadge value={h.new_status} />
                  <div className="text-muted">{h.changed_by} · {formatDate(h.changed_at)}{h.comment && ` · « ${h.comment} »`}</div></li>))}</ul>
            ) : <p className="small text-muted mb-0">Aucun changement de statut.</p>}
          </section>

          <section className="card-sunu p-4">
            <h2 className="h6 fw-bold mb-3">Traitement IA</h2>
            <dl className="sheet-dl small mb-0">
              <dt>Mode</dt><dd><ModeBadge mode={report.ai_mode} /></dd>
              <dt>État</dt><dd>{PROCESSING[report.processing_status]}</dd>
              <dt>Appels d'outils</dt><dd>{report.agent_iterations}</dd>
              <dt>Langue</dt><dd>{report.language_unverified ? "Non vérifiée (texte possiblement en wolof)" : "—"}</dd>
            </dl>
          </section>
        </div>
      </div>
    </AdminLayout>
  );
}
