// fichier: frontend/src/auth/AuthProvider.jsx
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import toast from "react-hot-toast";
import {
  getMe,
  login as apiLogin,
  logout as apiLogout,
  register as apiRegister,
  setUnauthorizedHandler,
} from "../services/api";
import { clearAuth, loadAuth, saveAuth } from "./tokenStore";

const AuthContext = createContext(null);
const EXPIRED_TOAST_ID = "auth-expired"; // un seul toast même si plusieurs requêtes échouent ensemble
const MAX_TIMEOUT_MS = 2147483647; // plafond de setTimeout

// État d'authentification global : status ∈ "checking" | "anonymous" | "authenticated".
// Le jeton ne vit que dans tokenStore (sessionStorage) ; aucun composant ne le lit.
export function AuthProvider({ children }) {
  const [auth, setAuth] = useState(loadAuth); // { token, expiresAt, user } | null
  const [status, setStatus] = useState(() => (auth ? "checking" : "anonymous"));

  // Purge locale : l'App repasse sur l'écran de connexion (et démonte tout l'espace utilisateur).
  const resetLocal = useCallback(() => {
    clearAuth();
    setAuth(null);
    setStatus("anonymous");
  }, []);

  const expire = useCallback(() => {
    resetLocal();
    toast.error("Connexion expirée — reconnectez-vous.", { id: EXPIRED_TOAST_ID });
  }, [resetLocal]);

  // Jeton rejeté par le Backend (expiré ou révoqué) -> déconnexion locale.
  useEffect(() => {
    setUnauthorizedHandler(expire);
    return () => setUnauthorizedHandler(null);
  }, [expire]);

  // Jeton retrouvé au chargement (F5) : revalidé auprès du Backend avant tout affichage (fail-closed).
  useEffect(() => {
    if (status !== "checking") return undefined;
    let cancelled = false;
    getMe()
      .then((user) => {
        if (cancelled) return;
        const stored = loadAuth();
        if (!stored) {
          resetLocal();
          return;
        }
        const next = { ...stored, user };
        saveAuth(next);
        setAuth(next);
        setStatus("authenticated");
      })
      .catch(() => {
        if (!cancelled) resetLocal();
      });
    return () => {
      cancelled = true;
    };
  }, [status, resetLocal]);

  // Déconnexion automatique à l'échéance du jeton, même sans requête.
  useEffect(() => {
    if (status !== "authenticated" || !auth?.expiresAt) return undefined;
    const delay = new Date(auth.expiresAt).getTime() - Date.now();
    if (!(delay > 0)) {
      expire();
      return undefined;
    }
    const timer = setTimeout(expire, Math.min(delay, MAX_TIMEOUT_MS));
    return () => clearTimeout(timer);
  }, [status, auth, expire]);

  const login = useCallback(async (username, password) => {
    const next = await apiLogin(username, password);
    saveAuth(next);
    setAuth(next);
    setStatus("authenticated");
    return next.user;
  }, []);

  const register = useCallback(
    async (username, password) => {
      await apiRegister(username, password);
      return login(username, password);
    },
    [login]
  );

  // Révocation côté serveur (best-effort) PUIS purge locale.
  const logout = useCallback(async () => {
    await apiLogout();
    resetLocal();
  }, [resetLocal]);

  const value = useMemo(
    () => ({ status, user: auth?.user ?? null, login, register, logout }),
    [status, auth, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// Hook personnalisé : accès à l'utilisateur connecté et aux actions d'authentification.
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth doit être utilisé dans <AuthProvider>.");
  return ctx;
}
