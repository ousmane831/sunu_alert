import { useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, Lock, LogIn, User } from "lucide-react";
import Logo from "../components/Logo.jsx";
import { login } from "../api/admin.js";
import { publicApi, errorMessage } from "../api/axios.js";
import { clearTokens, isAuthenticated, saveTokens } from "../utils/auth.js";

export default function AdminLogin() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(params.get("expired") ? "Votre session a expiré. Merci de vous reconnecter." : "");

  if (isAuthenticated()) return <Navigate to="/admin/dashboard" replace />;

  async function onSubmit(e) {
    e.preventDefault();
    if (!username || !password) return setError("Identifiant et mot de passe requis.");
    setBusy(true); setError("");
    try {
      const tokens = await login(username, password);
      // Vérifie que le compte est bien administrateur avant d'ouvrir le tableau de bord
      await publicApi.get("/auth/me/", { headers: { Authorization: `Bearer ${tokens.access}` } });
      saveTokens(tokens, username);
      setPassword("");
      navigate("/admin/dashboard");
    } catch (err) {
      clearTokens();
      setPassword("");
      const s = err?.response?.status;
      setError(s === 401 ? "Identifiant ou mot de passe incorrect." : s === 403 ? "Ce compte n'a pas accès à l'espace administrateur." : errorMessage(err));
    } finally { setBusy(false); }
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <Link to="/" className="d-block text-center mb-3 text-decoration-none"><Logo variant="full" size={150} /></Link>
        <h1 className="h4 fw-bold mb-1">Espace administrateur</h1>
        <p className="text-muted small mb-4">Connectez-vous pour consulter et traiter les signalements.</p>
        <form onSubmit={onSubmit} noValidate>
          <label className="form-label small fw-semibold" htmlFor="username">Identifiant</label>
          <div className="input-group mb-3"><span className="input-group-text"><User size={16} /></span>
            <input id="username" className="form-control" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} /></div>
          <label className="form-label small fw-semibold" htmlFor="password">Mot de passe</label>
          <div className="input-group mb-3"><span className="input-group-text"><Lock size={16} /></span>
            <input id="password" type="password" className="form-control" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></div>
          {error && <div className="alert alert-danger small d-flex gap-2 py-2"><AlertCircle size={16} className="flex-shrink-0 mt-1" />{error}</div>}
          <button className="btn btn-sunu w-100" type="submit" disabled={busy}>
            {busy ? <span className="spinner-border spinner-border-sm me-2" /> : <LogIn size={16} className="me-2" />}Se connecter
          </button>
        </form>
        <p className="small text-muted mt-4 mb-0 text-center">Accès sécurisé par jeton JWT. Aucun mot de passe n'est conservé dans le navigateur.</p>
      </div>
    </div>
  );
}
