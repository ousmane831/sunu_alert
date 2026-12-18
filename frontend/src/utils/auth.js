// Seuls les jetons JWT sont conservés (sessionStorage, effacés à la fermeture de l'onglet).
// Aucun mot de passe n'est jamais stocké côté frontend.
const ACCESS = "sunu_access";
const REFRESH = "sunu_refresh";
const USER = "sunu_user";

export const getAccessToken = () => sessionStorage.getItem(ACCESS);
export const getRefreshToken = () => sessionStorage.getItem(REFRESH);
export const setAccessToken = (t) => sessionStorage.setItem(ACCESS, t);
export const getUsername = () => sessionStorage.getItem(USER);

export function saveTokens({ access, refresh }, username) {
  sessionStorage.setItem(ACCESS, access);
  sessionStorage.setItem(REFRESH, refresh);
  if (username) sessionStorage.setItem(USER, username);
}

export function clearTokens() {
  [ACCESS, REFRESH, USER].forEach((k) => sessionStorage.removeItem(k));
}

export const isAuthenticated = () => Boolean(getAccessToken());
