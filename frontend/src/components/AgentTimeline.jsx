import { AlertTriangle, Ban, BrainCircuit, CheckCircle2, MinusCircle } from "lucide-react";
import { TOOL_ENGINE, TOOL_LABELS } from "../utils/labels.js";
import { ModeBadge } from "./Badges.jsx";

const AI_TOOLS = ["transcribe_audio", "analyze_image", "check_consistency", "muse_agent"];
const ICONS = { success: CheckCircle2, error: AlertTriangle, skipped: MinusCircle, refused: Ban };

export default function AgentTimeline({ trace = [], iterations }) {
  if (!trace.length) return <p className="text-muted small mb-0">Aucune étape enregistrée.</p>;
  return (
    <div>
      <div className="d-flex align-items-center gap-2 small text-muted mb-3">
        <BrainCircuit size={16} /> Le cerveau de l'agent choisit lui-même ses outils.
        {iterations != null && <span>· {iterations} appel(s) d'outil</span>}
      </div>
      <ol className="agent-timeline">
        {trace.map((s) => {
          const Icon = ICONS[s.status] || MinusCircle;
          return (
            <li key={s.step} className={`status-${s.status}`}>
              <span className="tl-dot"><Icon size={14} /></span>
              <div className="tl-body">
                <div className="d-flex flex-wrap align-items-center gap-2">
                  <strong>{s.step}. {TOOL_LABELS[s.tool] || s.tool}</strong>
                  <code className="small">{s.tool}</code>
                  <ModeBadge mode={s.mode} />
                  <span className="small text-muted ms-auto">{s.duration_ms} ms</span>
                </div>
                <div className="small text-muted">Moteur : {TOOL_ENGINE[s.tool] || "Django"}{s.mode === "demo" && AI_TOOLS.includes(s.tool) ? " — simulé, modèle non appelé" : ""}</div>
                {s.reason && <div className="small mt-1"><span className="text-muted">Raison :</span> {s.reason}</div>}
                {s.output_summary && <div className="small mt-1 tl-output">{s.output_summary}</div>}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
