import { useEffect, useRef, useState } from "react";
import { Camera, RefreshCw, SwitchCamera, X } from "lucide-react";

/**
 * Prise de photo directe.
 * - Si la caméra est accessible (contexte sécurisé : https ou localhost) : aperçu vidéo + capture.
 * - Sinon (ex. téléphone en http sur le réseau local) : ouverture de l'appareil photo natif
 *   via <input capture="environment">.
 */
export const canUseLiveCamera = () =>
  typeof window !== "undefined" && window.isSecureContext && !!navigator.mediaDevices?.getUserMedia;

export function NativeCameraInput({ inputRef, onFile }) {
  return (
    <input ref={inputRef} type="file" accept="image/*" capture="environment" hidden
      onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />
  );
}

export default function CameraCapture({ onCapture, onClose }) {
  const video = useRef(null);
  const stream = useRef(null);
  const [facing, setFacing] = useState("environment");
  const [error, setError] = useState("");
  const [shot, setShot] = useState(null); // { url, blob }

  useEffect(() => {
    let cancelled = false;
    async function start() {
      setError("");
      stop();
      try {
        const s = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: facing }, width: { ideal: 1920 }, height: { ideal: 1080 } }, audio: false,
        });
        if (cancelled) { s.getTracks().forEach((t) => t.stop()); return; }
        stream.current = s;
        if (video.current) { video.current.srcObject = s; await video.current.play().catch(() => {}); }
      } catch {
        setError("Impossible d'accéder à la caméra. Autorisez la caméra dans votre navigateur ou importez une photo.");
      }
    }
    if (!shot) start();
    return () => { cancelled = true; };
  }, [facing, shot]);

  useEffect(() => () => stop(), []);
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && close();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  });

  function stop() { stream.current?.getTracks().forEach((t) => t.stop()); stream.current = null; }
  function close() { stop(); if (shot) URL.revokeObjectURL(shot.url); onClose(); }

  function snap() {
    const v = video.current;
    if (!v?.videoWidth) return;
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 1920 / Math.max(v.videoWidth, v.videoHeight));
    canvas.width = Math.round(v.videoWidth * scale);
    canvas.height = Math.round(v.videoHeight * scale);
    canvas.getContext("2d").drawImage(v, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => { if (blob) { stop(); setShot({ blob, url: URL.createObjectURL(blob) }); } }, "image/jpeg", 0.88);
  }

  function retake() { URL.revokeObjectURL(shot.url); setShot(null); }

  function usePhoto() {
    const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
    onCapture(new File([shot.blob], `photo-${stamp}.jpg`, { type: "image/jpeg" }));
    URL.revokeObjectURL(shot.url);
    stop();
    onClose();
  }

  return (
    <div className="camera-modal" role="dialog" aria-modal="true" aria-label="Prendre une photo">
      <div className="camera-box">
        <div className="camera-head">
          <span className="fw-semibold"><Camera size={18} className="me-2" />Prendre une photo</span>
          <button type="button" className="btn btn-sm btn-link text-white" onClick={close} aria-label="Fermer"><X /></button>
        </div>
        <div className="camera-view">
          {error ? <div className="camera-error">{error}</div>
            : shot ? <img src={shot.url} alt="Photo prise" />
            : <video ref={video} playsInline muted autoPlay />}
        </div>
        <div className="camera-actions">
          {shot ? (
            <>
              <button type="button" className="btn btn-outline-light" onClick={retake}><RefreshCw size={16} className="me-1" />Reprendre</button>
              <button type="button" className="btn btn-sunu-red" onClick={usePhoto}>Utiliser cette photo</button>
            </>
          ) : (
            <>
              <button type="button" className="btn btn-outline-light btn-icon" title="Changer de caméra" disabled={!!error}
                onClick={() => setFacing((f) => (f === "environment" ? "user" : "environment"))}><SwitchCamera size={18} /></button>
              <button type="button" className="shutter" onClick={snap} disabled={!!error} aria-label="Prendre la photo" />
              <button type="button" className="btn btn-outline-light" onClick={close}>Annuler</button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
