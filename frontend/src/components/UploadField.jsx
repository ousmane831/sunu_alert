import { useRef } from "react";
import { RefreshCw, Trash2, Upload } from "lucide-react";

export default function UploadField({ icon: Icon, label, hint, accept, file, onChange, preview, children }) {
  const input = useRef(null);
  return (
    <div className={`upload-field ${file ? "has-file" : ""}`}>
      <input ref={input} type="file" accept={accept} hidden
        onChange={(e) => { onChange(e.target.files?.[0] || null); e.target.value = ""; }} />
      {!file ? (
        <button type="button" className="upload-empty" onClick={() => input.current?.click()}>
          <span className="upload-icon"><Icon size={22} /></span>
          <span className="fw-semibold">{label}</span>
          <span className="small text-muted">{hint}</span>
          <span className="btn btn-sm btn-outline-sunu mt-2"><Upload size={14} className="me-1" /> Importer un fichier</span>
        </button>
      ) : (
        <div className="upload-filled">
          {preview}
          <div className="d-flex align-items-center justify-content-between gap-2 mt-2">
            <span className="small text-truncate"><Icon size={14} className="me-1" />{file.name} · {(file.size / 1024 / 1024).toFixed(2)} Mo</span>
            <span className="d-flex gap-1 flex-shrink-0">
              <button type="button" className="btn btn-sm btn-light" onClick={() => input.current?.click()} title="Remplacer"><RefreshCw size={14} /></button>
              <button type="button" className="btn btn-sm btn-light text-danger" onClick={() => onChange(null)} title="Supprimer"><Trash2 size={14} /></button>
            </span>
          </div>
        </div>
      )}
      {children}
    </div>
  );
}
