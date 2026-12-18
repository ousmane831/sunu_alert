import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Clock, Eye, FilePlus2, Inbox, Loader2, RefreshCw, Search, ShieldAlert } from "lucide-react";
import AdminLayout from "../components/AdminLayout.jsx";
import StatCard from "../components/StatCard.jsx";
import LoadingState from "../components/LoadingState.jsx";
import { CategoryLabel, ModeBadge, SeverityBadge, StatusBadge } from "../components/Badges.jsx";
import { getDashboard, listReports } from "../api/admin.js";
import { errorMessage } from "../api/axios.js";
import { CATEGORIES, SEVERITIES, STATUSES, formatDate } from "../utils/labels.js";

// Couleurs du logo. Une seule teinte (bleu SUNU) : la catégorie est portée par l'axe,
// la priorité est ordinale (clair -> foncé), donc une rampe d'une seule teinte.
const NAVY = "#1c3f7a";
const SEVERITY_RAMP = { low: "#b9c8e3", medium: "#7d96c4", high: "#3d5c96", critical: "#021a3e" };
const GRID = "#e8ecf3";
const AXIS = "#5b6478";
const INK = "#1d2638";

function useIsNarrow(bp = 576) {
  const [narrow, setNarrow] = useState(() => window.innerWidth < bp);
  useEffect(() => {
    const on = () => setNarrow(window.innerWidth < bp);
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, [bp]);
  return narrow;
}

export default function Dashboard() {
  const narrow = useIsNarrow();
  const [stats, setStats] = useState(null);
  const [data, setData] = useState(null);
  const [filters, setFilters] = useState({ category: "", severity: "", report_status: "", search: "", needs_review: "" });
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadStats = useCallback(() => getDashboard().then(setStats).catch((e) => setError(errorMessage(e))), []);
  const loadList = useCallback(() => {
    setLoading(true);
    const params = { page, ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)) };
    listReports(params).then(setData).catch((e) => setError(errorMessage(e))).finally(() => setLoading(false));
  }, [filters, page]);

  useEffect(() => { loadStats(); }, [loadStats]);
  useEffect(() => { const t = setTimeout(loadList, 250); return () => clearTimeout(t); }, [loadList]);

  const setFilter = (k, v) => { setPage(1); setFilters((f) => ({ ...f, [k]: v })); };
  const refresh = () => { setError(""); loadStats(); loadList(); };
  const pages = data ? Math.max(1, Math.ceil(data.count / 10)) : 1;

  return (
    <AdminLayout>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
        <div>
          <h1 className="h3 fw-bold mb-0">Tableau de bord</h1>
          <div className="small text-muted">Données en temps réel issues de PostgreSQL
            {stats?.ai && <> · IA : <ModeBadge mode={stats.ai.mode} /></>}</div>
        </div>
        <button className="btn btn-outline-sunu btn-sm" onClick={refresh}><RefreshCw size={14} className="me-1" />Actualiser</button>
      </div>
      {error && <div className="alert alert-danger">{error}</div>}
      {stats?.ai?.mode === "real" && (!stats.ai.muse_configured || !stats.ai.seamless_configured) && (
        <div className="alert alert-warning small"><AlertTriangle size={16} className="me-1" />
          Mode REAL activé mais configuration incomplète : {!stats.ai.muse_configured && "Muse Glimmer 30B "}{!stats.ai.seamless_configured && "Seamless M4T v2 "}non configuré(s).</div>
      )}

      {!stats ? <LoadingState /> : (
        <>
          <div className="stat-grid mb-4">
            <StatCard icon={Inbox} label="Total des signalements" value={stats.total} tone="primary" />
            <StatCard icon={FilePlus2} label="Nouveaux" value={stats.new} tone="info" />
            <StatCard icon={Clock} label="En attente" value={stats.pending} tone="warning" />
            <StatCard icon={Loader2} label="En cours" value={stats.in_progress} tone="primary" />
            <StatCard icon={CheckCircle2} label="Résolus" value={stats.resolved} tone="success" />
            <StatCard icon={ShieldAlert} label="Vérification humaine" value={stats.needs_human_review} tone="danger"
              hint={stats.awaiting_clarification ? `${stats.awaiting_clarification} en attente de précision` : null} />
          </div>

          <div className="row g-3 mb-4">
            <div className="col-xl-5">
              <ChartCard title="Répartition par catégorie">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={stats.by_category} layout="vertical" margin={{ left: 10, right: 24 }}>
                    <CartesianGrid horizontal={false} stroke={GRID} />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: AXIS }} axisLine={false} tickLine={false} />
                    <YAxis type="category" dataKey="label" width={narrow ? 104 : 170} tick={{ fontSize: narrow ? 10 : 12, fill: INK }} axisLine={false} tickLine={false} />
                    <Tooltip cursor={{ fill: "rgba(28,63,122,.06)" }} formatter={(v) => [v, "Signalements"]} />
                    <Bar dataKey="count" fill={NAVY} radius={[0, 4, 4, 0]} barSize={16} label={{ position: "right", fontSize: 12, fill: INK }} />
                  </BarChart>
                </ResponsiveContainer>
              </ChartCard>
            </div>
            <div className="col-md-6 col-xl-3">
              <ChartCard title="Répartition par priorité proposée">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={stats.by_severity} margin={{ top: 16 }}>
                    <CartesianGrid vertical={false} stroke={GRID} />
                    <XAxis dataKey="label" tick={{ fontSize: narrow ? 10 : 11, fill: INK }} interval={0} axisLine={false} tickLine={false} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: AXIS }} axisLine={false} tickLine={false} width={28} />
                    <Tooltip cursor={{ fill: "rgba(28,63,122,.06)" }} formatter={(v) => [v, "Signalements"]} />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]} barSize={28} label={{ position: "top", fontSize: 12, fill: INK }}>
                      {stats.by_severity.map((s) => <Cell key={s.label} fill={SEVERITY_RAMP[s.key] || "#d3dae6"} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </ChartCard>
            </div>
            <div className="col-md-6 col-xl-4">
              <ChartCard title="Évolution (14 derniers jours)">
                <ResponsiveContainer width="100%" height={240}>
                  <AreaChart data={stats.timeline} margin={{ top: 10, right: 10 }}>
                    <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={NAVY} stopOpacity={0.25} /><stop offset="100%" stopColor={NAVY} stopOpacity={0} /></linearGradient></defs>
                    <CartesianGrid vertical={false} stroke={GRID} />
                    <XAxis dataKey="date" tickFormatter={(d) => d.slice(8, 10) + "/" + d.slice(5, 7)} tick={{ fontSize: 11, fill: AXIS }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: AXIS }} axisLine={false} tickLine={false} width={28} />
                    <Tooltip labelFormatter={(d) => new Date(d).toLocaleDateString("fr-FR", { dateStyle: "long" })} formatter={(v) => [v, "Signalements"]} />
                    <Area type="monotone" dataKey="count" stroke={NAVY} strokeWidth={2} fill="url(#g)" dot={false} activeDot={{ r: 5 }} />
                  </AreaChart>
                </ResponsiveContainer>
              </ChartCard>
            </div>
          </div>
        </>
      )}

      <div className="card-sunu p-3 p-md-4">
        <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <h2 className="h5 fw-bold mb-0">Signalements</h2>
          <span className="small text-muted">{data ? `${data.count} résultat(s)` : ""}</span>
        </div>
        <div className="row g-2 mb-3">
          <div className="col-md-3"><div className="input-group input-group-sm"><span className="input-group-text"><Search size={14} /></span>
            <input className="form-control" placeholder="Référence ou lieu" value={filters.search} onChange={(e) => setFilter("search", e.target.value)} /></div></div>
          <div className="col-6 col-md-2"><select className="form-select form-select-sm" value={filters.category} onChange={(e) => setFilter("category", e.target.value)}>
            <option value="">Toutes catégories</option>{Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div className="col-6 col-md-2"><select className="form-select form-select-sm" value={filters.severity} onChange={(e) => setFilter("severity", e.target.value)}>
            <option value="">Toutes priorités</option>{Object.entries(SEVERITIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div className="col-6 col-md-2"><select className="form-select form-select-sm" value={filters.report_status} onChange={(e) => setFilter("report_status", e.target.value)}>
            <option value="">Tous statuts</option>{Object.entries(STATUSES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div className="col-6 col-md-3"><select className="form-select form-select-sm" value={filters.needs_review} onChange={(e) => setFilter("needs_review", e.target.value)}>
            <option value="">Tous les dossiers</option><option value="1">Vérification humaine requise</option></select></div>
        </div>
        <div className="table-responsive">
          <table className="table table-sunu table-cards align-middle mb-0">
            <thead><tr><th>Référence</th><th>Date</th><th>Catégorie</th><th>Localisation</th><th>Priorité</th><th>Statut</th><th></th></tr></thead>
            <tbody>
              {loading && !data && <tr className="row-full"><td colSpan={7}><LoadingState /></td></tr>}
              {data?.results?.length === 0 && <tr className="row-full"><td colSpan={7} className="text-center text-muted py-4">Aucun signalement ne correspond aux filtres.</td></tr>}
              {data?.results?.map((r) => (
                <tr key={r.id}>
                  <td className="text-nowrap" data-label="Référence"><span className="fw-semibold">{r.reference}</span>
                    <div className="d-flex gap-1 mt-1"><ModeBadge mode={r.ai_mode} />{r.needs_human_review && <span className="badge badge-soft-orange" title="Vérification humaine requise"><ShieldAlert size={11} /></span>}</div></td>
                  <td className="small text-nowrap" data-label="Date">{formatDate(r.created_at)}</td>
                  <td className="small" data-label="Catégorie"><CategoryLabel value={r.category} /></td>
                  <td className="small text-truncate td-location" data-label="Localisation">{r.location || <span className="text-muted">—</span>}</td>
                  <td data-label="Priorité"><SeverityBadge value={r.severity} /></td>
                  <td data-label="Statut"><StatusBadge value={r.report_status} /></td>
                  <td className="text-end td-action"><Link to={`/admin/reports/${r.id}`} className="btn btn-sm btn-outline-sunu text-nowrap"><Eye size={14} className="me-1" />Consulter</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {data && pages > 1 && (
          <div className="d-flex justify-content-end align-items-center gap-2 mt-3">
            <button className="btn btn-sm btn-light" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={16} /></button>
            <span className="small">Page {page} / {pages}</span>
            <button className="btn btn-sm btn-light" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight size={16} /></button>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}

function ChartCard({ title, children }) {
  return <div className="card-sunu p-3 h-100 overflow-hidden"><h2 className="h6 fw-bold mb-3">{title}</h2>{children}</div>;
}
