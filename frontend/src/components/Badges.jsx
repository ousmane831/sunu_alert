import { CATEGORIES, SEVERITIES, STATUSES, severityClass, statusClass } from "../utils/labels.js";

export const ModeBadge = ({ mode }) =>
  mode === "real" ? <span className="badge badge-real">REAL</span> : <span className="badge badge-demo">DEMO</span>;

export const SeverityBadge = ({ value }) =>
  value ? <span className={`badge ${severityClass(value)}`}>{SEVERITIES[value]}</span> : <span className="text-muted">—</span>;

export const StatusBadge = ({ value }) => <span className={`badge ${statusClass(value)}`}>{STATUSES[value] || value}</span>;

export const CategoryLabel = ({ value }) => (value ? CATEGORIES[value] || value : <span className="text-muted">Non classé</span>);
