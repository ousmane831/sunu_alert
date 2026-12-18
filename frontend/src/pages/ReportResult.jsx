import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { CheckCircle2, Copy, KeyRound, MessageCircleQuestion, Send } from "lucide-react";
import ReportSheet from "../components/ReportSheet.jsx";
import LoadingState from "../components/LoadingState.jsx";
import { clarifyReport, fetchTrackedMedia } from "../api/reports.js";
import { errorMessage } from "../api/axios.js";

function loadInitial(state) {
  if (state?.report) return state.report;
  try { return JSON.parse(sessionStorage.getItem("sunu_last_report")); } catch { return null; }
}

export default function ReportResult() {
  const { state } = useLocation();
  const [report, setReport] = useState(() => loadInitial(state));
  if (!report) {
    return (
      <div className="container py-5 text-center">
        <p className="text-muted">Aucun signalement à afficher.</p>
        <Link to="/signaler" className="btn btn-sunu">Faire un signalement</Link>
      </div>
    );
  }
  const code = report.tracking_code;
  const update = (r) => {
    const merged = { ...r, tracking_code: code };
    sessionStorage.setItem("sunu_last_report", JSON.stringify(merged));
    setReport(merged);
  };

  return (
    <div className="page-header-bg">
      <div className="container py-5" style={{ maxWidth: 1040 }}>
        <div className="success-banner no-print">
          <CheckCircle2 size={28} />
          <div className="flex-grow-1">
            <div className="fw-bold">Votre signalement est enregistré.</div>
            <div className="small opacity-75">Conservez votre référence et votre code de suivi : ils sont nécessaires pour consulter votre dossier.</div>
          </div>
        </div>
        <TrackingCodes reference={report.reference} code={code} />
        {report.awaiting_clarification && <ClarificationBox report={report} code={code} onDone={update} />}
        <ReportSheet report={report} loadMedia={(kind) => fetchTrackedMedia(report.reference, code, kind)} />
        <div className="d-flex gap-2 justify-content-center mt-4 no-print">
          <Link to="/signaler" className="btn btn-outline-sunu">Nouveau signalement</Link>
          <Link to="/suivi" className="btn btn-sunu">Suivre un signalement</Link>
        </div>
      </div>
    </div>
  );
}

function TrackingCodes({ reference, code }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard?.writeText(`Référence : ${reference}\nCode de suivi : ${code}`);
    setCopied(true); setTimeout(() => setCopied(false), 2000);
  };
  return (
    <div className="tracking-box">
      <KeyRound size={22} className="text-brand flex-shrink-0" />
      <div><div className="small text-muted">Référence</div><div className="code">{reference}</div></div>
      <div><div className="small text-muted">Code de suivi (confidentiel)</div><div className="code">{code || "—"}</div></div>
      <button className="btn btn-sm btn-outline-sunu ms-md-auto no-print" onClick={copy}><Copy size={14} className="me-1" />{copied ? "Copié" : "Copier"}</button>
    </div>
  );
}

export function ClarificationBox({ report, code, onDone }) {
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function send(e) {
    e.preventDefault();
    if (answer.trim().length < 2) return setError("Merci de saisir une réponse.");
    setBusy(true); setError("");
    try { onDone(await clarifyReport(report.reference, code, answer.trim())); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }
  return (
    <form className="clarify-box no-print" onSubmit={send}>
      <div className="d-flex gap-2 align-items-start mb-2">
        <MessageCircleQuestion size={22} className="flex-shrink-0" />
        <div><div className="fw-bold">L'agent a besoin d'une précision</div><div>{report.clarification_question}</div></div>
      </div>
      {busy ? <LoadingState label="L'agent reprend l'analyse…" /> : (
        <>
          <div className="input-group">
            <input className="form-control" maxLength={1000} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Votre réponse…" autoFocus />
            <button className="btn btn-sunu" type="submit"><Send size={16} className="me-1" />Répondre</button>
          </div>
          {error && <div className="text-danger small mt-1">{error}</div>}
          <div className="small opacity-75 mt-1">Une seule question est posée. Sans réponse, votre dossier sera examiné par un agent.</div>
        </>
      )}
    </form>
  );
}
