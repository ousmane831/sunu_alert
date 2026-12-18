import { useState } from "react";
import { AlertCircle, Search } from "lucide-react";
import ReportSheet from "../components/ReportSheet.jsx";
import LoadingState from "../components/LoadingState.jsx";
import { fetchTrackedMedia, trackReport } from "../api/reports.js";
import { errorMessage } from "../api/axios.js";
import { ClarificationBox } from "./ReportResult.jsx";

export default function TrackReport() {
  const [reference, setReference] = useState("");
  const [code, setCode] = useState("");
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function onSubmit(e) {
    e.preventDefault();
    if (!reference.trim() || !code.trim()) return setError("Saisissez votre référence et votre code de suivi.");
    setBusy(true); setError(""); setReport(null);
    try { setReport(await trackReport(reference.trim().toUpperCase(), code.trim().toUpperCase())); }
    catch (err) { setError(errorMessage(err, "Signalement introuvable.")); }
    finally { setBusy(false); }
  }

  return (
    <div className="page-header-bg">
      <div className="container py-5" style={{ maxWidth: 1040 }}>
        <div className="mb-4">
          <span className="eyebrow">Suivi</span>
          <h1 className="h2 fw-bold">Suivre mon signalement</h1>
          <p className="text-muted mb-0">Le code de suivi vous a été remis lors de l'envoi. Il n'est jamais stocké en clair sur nos serveurs.</p>
        </div>
        <form className="card-sunu p-4 mb-4 no-print" onSubmit={onSubmit}>
          <div className="row g-3 align-items-end">
            <div className="col-md-5"><label className="form-label fw-semibold" htmlFor="ref">Référence</label>
              <input id="ref" className="form-control" placeholder="SA-20261218-XXXXXX" value={reference} onChange={(e) => setReference(e.target.value)} /></div>
            <div className="col-md-4"><label className="form-label fw-semibold" htmlFor="code">Code de suivi</label>
              <input id="code" className="form-control" type="password" autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} /></div>
            <div className="col-md-3"><button className="btn btn-sunu w-100" type="submit" disabled={busy}><Search size={16} className="me-1" />Consulter</button></div>
          </div>
          {error && <div className="alert alert-danger d-flex gap-2 mt-3 mb-0"><AlertCircle size={18} />{error}</div>}
        </form>
        {busy && <LoadingState />}
        {report && (
          <>
            {report.awaiting_clarification && (
              <ClarificationBox report={report} code={code.trim().toUpperCase()} onDone={setReport} />
            )}
            <ReportSheet report={report} loadMedia={(kind) => fetchTrackedMedia(report.reference, code.trim().toUpperCase(), kind)} />
          </>
        )}
      </div>
    </div>
  );
}
