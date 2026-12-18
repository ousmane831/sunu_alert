import axios from "axios";
import { clearTokens, getAccessToken, getRefreshToken, setAccessToken } from "../utils/auth.js";

export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";

// Client public : aucune authentification
export const publicApi = axios.create({ baseURL: API_URL, timeout: 120000 });

// Client administrateur : ajoute automatiquement le JWT et gère 401/403
export const adminApi = axios.create({ baseURL: API_URL, timeout: 30000 });

adminApi.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing = null;

adminApi.interceptors.response.use(
  (res) => res,
  async (error) => {
    const { response, config } = error;
    if (response?.status === 401 && !config._retried && getRefreshToken()) {
      config._retried = true;
      try {
        refreshing = refreshing || publicApi.post("/auth/token/refresh/", { refresh: getRefreshToken() });
        const { data } = await refreshing;
        setAccessToken(data.access);
        config.headers.Authorization = `Bearer ${data.access}`;
        return adminApi(config);
      } catch {
        /* le refresh a échoué : on déconnecte */
      } finally {
        refreshing = null;
      }
    }
    if (response?.status === 401) {
      clearTokens();
      window.location.assign("/admin/login?expired=1");
    }
    return Promise.reject(error);
  }
);

export function errorMessage(error, fallback = "Une erreur est survenue.") {
  const r = error?.response;
  if (!r) return "Impossible de joindre le serveur SUNU ALERT. Vérifiez que le backend est démarré.";
  if (r.status === 403) return "Accès refusé : vous n'avez pas les droits nécessaires.";
  if (r.status === 429) return "Trop de requêtes. Merci de patienter quelques minutes.";
  const d = r.data;
  if (typeof d === "string") return fallback;
  if (d?.detail) return d.detail;
  if (d?.non_field_errors) return d.non_field_errors.join(" ");
  if (d && typeof d === "object") {
    const first = Object.values(d).flat()[0];
    if (typeof first === "string") return first;
  }
  return fallback;
}
