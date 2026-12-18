export default function LoadingState({ label = "Chargement…", steps }) {
  return (
    <div className="loading-state">
      <div className="sunu-spinner" />
      <div className="fw-semibold mt-3">{label}</div>
      {steps && (
        <ul className="list-unstyled small text-muted mt-2 mb-0">
          {steps.map((s) => <li key={s}>{s}</li>)}
        </ul>
      )}
    </div>
  );
}
