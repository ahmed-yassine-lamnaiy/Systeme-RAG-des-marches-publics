// fichier: frontend/src/auth/tokenStore.js
// SEUL accès au jeton côté client. sessionStorage = état TEMPORAIRE :
// conservé au rechargement (F5), effacé à la fermeture de l'onglet.
const KEY = "rag.auth"; // { token, expiresAt, user: { id, username } }

// Lit l'état d'authentification ; un état illisible ou expiré est purgé et jamais renvoyé.
export function loadAuth() {
  try {
    const auth = JSON.parse(sessionStorage.getItem(KEY) || "null");
    if (!auth?.token || !(new Date(auth.expiresAt).getTime() > Date.now())) {
      sessionStorage.removeItem(KEY);
      return null;
    }
    return auth;
  } catch {
    sessionStorage.removeItem(KEY);
    return null;
  }
}

export function saveAuth(auth) {
  sessionStorage.setItem(KEY, JSON.stringify(auth));
}

export function clearAuth() {
  sessionStorage.removeItem(KEY);
}

export function getToken() {
  return loadAuth()?.token ?? null;
}
