import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, Aperture, Camera, FileAudio, Info, MapPin, Mic, Send, Square } from "lucide-react";
import UploadField from "../components/UploadField.jsx";
import CameraCapture, { NativeCameraInput, canUseLiveCamera } from "../components/CameraCapture.jsx";
import LoadingState from "../components/LoadingState.jsx";
import { submitReport } from "../api/reports.js";
import { errorMessage } from "../api/axios.js";
import { CATEGORIES } from "../utils/labels.js";

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const AUDIO_EXT = ["wav", "mp3", "m4a", "webm", "ogg"];
const MAX_IMAGE = 10 * 1024 * 1024;
const MAX_AUDIO = 20 * 1024 * 1024;

/** Redimensionne une image (2000 px max) et la convertit en JPEG. Retourne null si le navigateur ne sait pas la lire. */
async function compressImage(file) {
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, 2000 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.86));
    if (!blob) return null;
    return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg" });
  } catch {
    return null;
  }
}

export default function ReportForm() {
  const navigate = useNavigate();
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState("");
  const [image, setImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [audio, setAudio] = useState(null);
  const [audioPreview, setAudioPreview] = useState(null);
  const [audioLanguage, setAudioLanguage] = useState("fr");
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [progress, setProgress] = useState(0);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [cameraOpen, setCameraOpen] = useState(false);
  const nativeCamera = useRef(null);
  const recorder = useRef(null);
  const timer = useRef(null);
  const canRecord = typeof window !== "undefined" && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

  useEffect(() => {
    if (!image) { setImagePreview(null); return; }
    const url = URL.createObjectURL(image); setImagePreview(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);
  useEffect(() => {
    if (!audio) { setAudioPreview(null); return; }
    const url = URL.createObjectURL(audio); setAudioPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [audio]);
  useEffect(() => () => { clearInterval(timer.current); stopTracks(); }, []);

  function openCamera() {
    if (canUseLiveCamera()) setCameraOpen(true);
    else nativeCamera.current?.click(); // appareil photo natif du téléphone
  }

  function stopTracks() { recorder.current?.stream?.getTracks().forEach((t) => t.stop()); }

  async function pickImage(f) {
    setErrors((e) => ({ ...e, image: null }));
    if (!f) return setImage(null);
    // Photos de téléphone : conversion en JPEG et réduction (HEIC, fichiers lourds)
    if (!IMAGE_TYPES.includes(f.type) || f.size > 3 * 1024 * 1024) f = (await compressImage(f)) || f;
    if (!IMAGE_TYPES.includes(f.type)) return setErrors((e) => ({ ...e, image: "Formats acceptés : JPEG, PNG, WebP." }));
    if (f.size > MAX_IMAGE) return setErrors((e) => ({ ...e, image: "L'image dépasse 10 Mo." }));
    setImage(f);
  }
  function pickAudio(f) {
    setErrors((e) => ({ ...e, audio: null }));
    if (!f) return setAudio(null);
    const ext = f.name.split(".").pop().toLowerCase();
    if (!AUDIO_EXT.includes(ext)) return setErrors((e) => ({ ...e, audio: "Formats acceptés : WAV, MP3, M4A, WebM." }));
    if (f.size > MAX_AUDIO) return setErrors((e) => ({ ...e, audio: "Le fichier audio dépasse 20 Mo." }));
    setAudio(f);
  }

  async function startRecording() {
    setErrors((e) => ({ ...e, audio: null }));
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mime = ["audio/webm", "audio/mp4", "audio/ogg"].find((m) => MediaRecorder.isTypeSupported?.(m)) || "";
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      const chunks = [];
      rec.ondataavailable = (ev) => ev.data.size && chunks.push(ev.data);
      rec.onstop = () => {
        const type = rec.mimeType || "audio/webm";
        const ext = type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : "webm";
        const blob = new Blob(chunks, { type });
        pickAudio(new File([blob], `message-vocal.${ext}`, { type }));
        stopTracks();
      };
      recorder.current = rec;
      rec.start();
      setRecording(true); setSeconds(0);
      timer.current = setInterval(() => setSeconds((s) => {
        if (s + 1 >= 120) stopRecording();
        return s + 1;
      }), 1000);
    } catch {
      setErrors((e) => ({ ...e, audio: "Micro inaccessible. Autorisez le micro ou importez un fichier audio." }));
    }
  }
  function stopRecording() {
    clearInterval(timer.current);
    if (recorder.current?.state === "recording") recorder.current.stop();
    setRecording(false);
  }

  function validate() {
    const e = {};
    if (!description.trim() && !image && !audio) e.content = "Ajoutez au moins une description, une photo ou un message vocal.";
    if (description.trim() && description.trim().length < 5 && !image && !audio) e.description = "La description est trop courte.";
    if (location.length > 255) e.location = "255 caractères maximum.";
    setErrors((prev) => ({ ...prev, ...e, ...(e.content ? {} : { content: null }) }));
    return !Object.values(e).some(Boolean);
  }

  async function onSubmit(ev) {
    ev.preventDefault();
    setSubmitError("");
    if (recording) stopRecording();
    if (!validate()) return;
    const fd = new FormData();
    if (description.trim()) fd.append("description", description.trim());
    if (category) fd.append("category", category);
    if (location.trim()) fd.append("location", location.trim());
    if (image) fd.append("image", image);
    if (audio) { fd.append("audio", audio); fd.append("audio_language", audioLanguage); }
    setSubmitting(true); setProgress(0);
    window.scrollTo({ top: 0, behavior: "smooth" });
    try {
      const report = await submitReport(fd, (e) => e.total && setProgress(Math.round((e.loaded / e.total) * 100)));
      sessionStorage.setItem("sunu_last_report", JSON.stringify(report));
      navigate("/signalement/resultat", { state: { report } });
    } catch (err) {
      setSubmitError(errorMessage(err, "Le signalement n'a pas pu être envoyé."));
      setSubmitting(false);
    }
  }

  if (submitting) {
    return (
      <div className="container py-5 loading-page" style={{ maxWidth: 640 }}>
        <div className="card-sunu p-4 p-md-5 text-center w-100">
          <LoadingState
            label={progress < 100 ? `Envoi du signalement… ${progress} %` : "L'agent analyse votre signalement…"}
            steps={["Enregistrement sécurisé du dossier", audio && "Transcription du message vocal", image && "Analyse de la photographie", "Recherche de signalements similaires", "Rédaction de la fiche"].filter(Boolean)}
          />
          <div className="progress mt-4" style={{ height: 6 }}><div className="progress-bar progress-brand" style={{ width: `${progress < 100 ? progress * 0.6 : 85}%` }} /></div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-header-bg">
      <div className="container py-5" style={{ maxWidth: 880 }}>
        <div className="mb-4">
          <span className="eyebrow">Nouveau signalement</span>
          <h1 className="h2 fw-bold">Signaler un problème</h1>
          <p className="text-muted mb-0">Décrivez le problème avec ce qui vous est le plus simple : un texte, une photo ou un message vocal. Un seul suffit.</p>
        </div>

        <form className="card-sunu p-4 p-md-5" onSubmit={onSubmit} noValidate>
          {errors.content && <div className="alert alert-warning d-flex gap-2"><AlertCircle size={18} />{errors.content}</div>}

          <div className="mb-4">
            <label className="form-label fw-semibold" htmlFor="description">Description du problème</label>
            <textarea id="description" className={`form-control ${errors.description ? "is-invalid" : ""}`} rows={4} maxLength={5000}
              placeholder="Ex. : Il y a beaucoup d'ordures devant l'école depuis plusieurs jours…"
              value={description} onChange={(e) => setDescription(e.target.value)} />
            <div className="d-flex justify-content-between"><div className="invalid-feedback d-block">{errors.description}</div><small className="text-muted">{description.length}/5000</small></div>
          </div>

          <div className="row g-4 mb-4">
            <div className="col-md-6">
              <label className="form-label fw-semibold">Photographie <span className="text-muted fw-normal">(facultatif)</span></label>
              <UploadField icon={Camera} label="Ajouter une photo" hint="JPEG, PNG ou WebP · 10 Mo max" accept="image/jpeg,image/png,image/webp"
                file={image} onChange={pickImage} preview={imagePreview && <img src={imagePreview} alt="Aperçu" className="upload-preview" />}>
                {!image && (
                  <button type="button" className="btn btn-sunu-red btn-sm w-100 mt-2" onClick={openCamera}><Aperture size={14} className="me-1" />Prendre une photo</button>
                )}
              </UploadField>
              <NativeCameraInput inputRef={nativeCamera} onFile={pickImage} />
              {cameraOpen && <CameraCapture onCapture={pickImage} onClose={() => setCameraOpen(false)} />}
              {errors.image && <div className="text-danger small mt-1">{errors.image}</div>}
            </div>
            <div className="col-md-6">
              <label className="form-label fw-semibold">Message vocal <span className="text-muted fw-normal">(facultatif)</span></label>
              {recording ? (
                <div className="upload-field recording">
                  <div className="rec-dot" />
                  <div className="fw-semibold">Enregistrement en cours… {String(Math.floor(seconds / 60)).padStart(2, "0")}:{String(seconds % 60).padStart(2, "0")}</div>
                  <button type="button" className="btn btn-danger btn-sm mt-2" onClick={stopRecording}><Square size={14} className="me-1" />Arrêter</button>
                </div>
              ) : (
                <UploadField icon={FileAudio} label="Importer un audio" hint="WAV, MP3, M4A ou WebM · 20 Mo max" accept=".wav,.mp3,.m4a,.webm,.ogg,audio/*"
                  file={audio} onChange={pickAudio} preview={audioPreview && <audio controls src={audioPreview} className="w-100" />}>
                  {!audio && canRecord && (
                    <button type="button" className="btn btn-sunu-red btn-sm w-100 mt-2" onClick={startRecording}><Mic size={14} className="me-1" />Enregistrer avec le micro</button>
                  )}
                </UploadField>
              )}
              {errors.audio && <div className="text-danger small mt-1">{errors.audio}</div>}
              {audio && (
                <div className="mt-3">
                  <label className="form-label small fw-semibold" htmlFor="audio_language">Langue du message vocal</label>
                  <select id="audio_language" className="form-select form-select-sm" value={audioLanguage} onChange={(e) => setAudioLanguage(e.target.value)}>
                    <option value="fr">Français</option><option value="wo">Wolof</option><option value="other">Autre langue</option>
                  </select>
                  {audioLanguage !== "fr" && (
                    <div className="form-text d-flex gap-1"><Info size={14} className="flex-shrink-0 mt-1" />
                      Cette langue n'est pas prise en charge par la transcription automatique. Votre message sera conservé et écouté par un agent.</div>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="row g-4 mb-4">
            <div className="col-md-7">
              <label className="form-label fw-semibold" htmlFor="location"><MapPin size={15} className="me-1" />Localisation</label>
              <input id="location" className={`form-control ${errors.location ? "is-invalid" : ""}`} maxLength={255}
                placeholder="Quartier, commune, repère (ex. : Pikine, devant l'école élémentaire)"
                value={location} onChange={(e) => setLocation(e.target.value)} />
              <div className="form-text">Si vous l'omettez, l'agent pourra vous la demander.</div>
            </div>
            <div className="col-md-5">
              <label className="form-label fw-semibold" htmlFor="category">Catégorie <span className="text-muted fw-normal">(facultatif)</span></label>
              <select id="category" className="form-select" value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="">Je ne sais pas — laisser l'IA proposer</option>
                {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </div>
          </div>

          {submitError && <div className="alert alert-danger d-flex gap-2"><AlertCircle size={18} className="flex-shrink-0" />{submitError}</div>}

          <div className="d-flex flex-column flex-md-row align-items-md-center justify-content-between gap-3 pt-2 border-top">
            <small className="text-muted pt-3">Vos fichiers sont uniquement accessibles aux administrateurs et à vous, grâce à votre code de suivi.</small>
            <button type="submit" className="btn btn-sunu-red btn-lg mt-3 submit-btn text-nowrap flex-shrink-0"><Send size={18} className="me-2" />Envoyer le signalement</button>
          </div>
        </form>
      </div>
    </div>
  );
}
