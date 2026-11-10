// fichier: frontend/src/services/api.js
import axios from "axios";
import { getToken } from "../auth/tokenStore";

// Base URL du Backend V3 (CORS activé côté serveur). Surcharge via .env (VITE_API_URL).
const baseURL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// La génération locale (Ollama sur CPU) est bien plus lente que l'ancien LLM distant.
const ASK_TIMEOUT_MS = 300000;

export const api = axios.create({ baseURL, timeout: 120000 });

// ───────────────────────── Authentification (jeton Bearer) ─────────────────────────
let onUnauthorized = null;

// Enregistré par AuthProvider : appelé quand le Backend rejette le jeton COURANT (401).
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

// Le jeton est relu à CHAQUE requête (jamais mis en cache dans ce module).
api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(undefined, (error) => {
  const url = error.config?.url ?? "";
  const isAuthForm = url.startsWith("/auth/login") || url.startsWith("/auth/register");
  const token = getToken();
  const sentAuth = error.config?.headers?.Authorization;
  // Une requête tardive d'un compte précédent ne doit pas déconnecter le compte actuel.
  if (error.response?.status === 401 && !isAuthForm && token && sentAuth === `Bearer ${token}`) {
    onUnauthorized?.();
  }
  return Promise.reject(error);
});

// ───────────────────────── Gestion des erreurs ─────────────────────────
// Traduit une erreur axios en message FR lisible et actionnable.
function toMessage(error) {
  // 0) Requête annulée (AbortController) → cas distinct des erreurs réseau.
  if (error.code === "ERR_CANCELED" || error.name === "CanceledError") return "Upload annulé.";

  // 1) Le Backend renvoie souvent un { detail: "..." } explicite → on le privilégie.
  const detail = error.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;

  // 2) Erreurs réseau / délai (pas de réponse HTTP).
  if (error.code === "ECONNABORTED") return "Délai dépassé — la réponse a mis trop de temps. Réessayez.";
  if (error.message === "Network Error")
    return "Backend injoignable (serveur arrêté ou CORS non activé ?).";

  // 3) Repli par code HTTP.
  switch (error.response?.status) {
    case 400: return "Requête invalide.";
    case 401: return "Connexion expirée — reconnectez-vous.";
    case 403: return "Action non autorisée.";
    case 404: return "Ressource introuvable (session ou document supprimé ?).";
    case 409: return "Conflit : cette ressource existe déjà.";
    case 413: return "Fichier trop volumineux pour le serveur.";
    case 415: return "Type de fichier non supporté (PDF attendu).";
    case 422: return "Données invalides (vérifiez le fichier ou les champs).";
    case 429: return "Trop de tentatives — réessayez dans quelques minutes.";
    case 500: return "Erreur interne du serveur. Réessayez plus tard.";
    case 503: return "Le modèle local (Ollama) est indisponible. Vérifiez qu'il est lancé.";
    default:  return "Une erreur inattendue est survenue.";
  }
}

// Enveloppe un appel : exécute, ou relance une Error au message FR.
async function call(promise) {
  try {
    return await promise;
  } catch (error) {
    throw new Error(toMessage(error));
  }
}

// ───────────────────────── Normalisation (snake_case → objets JS stables) ─────────────────────────
function normUser(u) {
  return { id: u.id, username: u.username };
}

function normSession(s) {
  return {
    id: s.session_id,
    reference: s.reference,
    mode: s.mode, // "CLASSIC" | "GUIDED"
    createdAt: s.created_at,
    updatedAt: s.updated_at,
  };
}

function normDocument(d) {
  return {
    id: d.id,
    filename: d.nom_fichier,
    statut: d.statut, // ex: "indexe"
    nbPages: d.nb_pages ?? null,
    phase: d.phase ?? null,
    category: d.category ?? null,
  };
}

function normPassage(p) {
  return {
    texte: p.texte,
    fichier: p.nom_fichier,
    page: p.page ?? null,
    position: p.position ?? null,
    score: p.score ?? null,
    elementType: p.element_type ?? null,
    phase: p.phase ?? null,
    category: p.category ?? null,
  };
}

function normAnswer(a) {
  return {
    reponse: a.reponse,
    estRepondu: a.est_repondu,
    scoreConfiance: a.score_confiance ?? null,
    passages: (a.passages ?? []).map(normPassage),
  };
}

function normMessage(m) {
  return {
    id: m.id,
    role: m.role, // "user" | "assistant"
    content: m.content,
    createdAt: m.created_at,
  };
}

// ───────────────────────── Authentification ─────────────────────────
// POST /auth/login — renvoie le jeton (à stocker par AuthProvider via tokenStore).
export async function login(username, password) {
  const { data } = await call(api.post("/auth/login", { username, password }));
  return { token: data.access_token, expiresAt: data.expires_at, user: normUser(data.user) };
}

// POST /auth/register — crée un compte (la connexion est une étape distincte).
export async function register(username, password) {
  const { data } = await call(api.post("/auth/register", { username, password }));
  return normUser(data);
}

// POST /auth/logout — révocation côté serveur, best-effort : la purge locale a lieu quoi qu'il arrive.
export async function logout() {
  try {
    await api.post("/auth/logout");
  } catch {
    // jeton déjà expiré ou Backend injoignable : rien à révoquer de plus côté client
  }
}

// GET /auth/me — revalide un jeton retrouvé dans sessionStorage (rechargement de page).
export async function getMe() {
  const { data } = await call(api.get("/auth/me"));
  return normUser(data);
}

// ───────────────────────── Sessions ─────────────────────────
// POST /sessions — crée une session (= un marché public) pour l'utilisateur connecté.
export async function createSession(reference, mode = "CLASSIC") {
  const { data } = await call(api.post("/sessions", { reference, mode }));
  return normSession(data);
}

// GET /sessions — sessions de l'utilisateur connecté UNIQUEMENT (filtrage côté Backend).
export async function listSessions() {
  const { data } = await call(api.get("/sessions"));
  return (data ?? []).map(normSession);
}

// GET /sessions/{id} — détail d'une session (404 si inconnue ou appartenant à un autre).
export async function getSession(sessionId) {
  const { data } = await call(api.get(`/sessions/${sessionId}`));
  return normSession(data);
}

// DELETE /sessions/{id} — supprime la session et TOUTES ses données (204).
export async function deleteSession(sessionId) {
  await call(api.delete(`/sessions/${sessionId}`));
}

// ───────────────────────── Documents (session-scoped) ─────────────────────────
// GET /sessions/{id}/documents — documents de CETTE session uniquement.
export async function listDocuments(sessionId) {
  const { data } = await call(api.get(`/sessions/${sessionId}/documents`));
  return (data ?? []).map(normDocument);
}

// POST /sessions/{id}/documents — téléverse un PDF (multipart). meta={phase,category} en GUIDED.
// options = { onProgress?(0..100), signal? } — `signal` est un AbortSignal (annulation).
export async function uploadDocument(sessionId, file, meta = {}, options = {}) {
  const { onProgress, signal } = options;
  const form = new FormData();
  form.append("file", file);
  if (meta.phase) form.append("phase", meta.phase);
  if (meta.category) form.append("category", meta.category);

  const { data } = await call(
    api.post(`/sessions/${sessionId}/documents`, form, {
      headers: { "Content-Type": "multipart/form-data" },
      signal, // permet l'annulation via AbortController
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total));
      },
    })
  );
  return { documentId: data.document_id, statut: data.statut };
}

// DELETE /sessions/{id}/documents/{documentId} — retire un document de la session (204).
export async function deleteDocument(sessionId, documentId) {
  await call(api.delete(`/sessions/${sessionId}/documents/${documentId}`));
}

// ───────────────────────── Questions & messages (session-scoped) ─────────────────────────
// POST /sessions/{id}/ask — pose une question (SYNCHRONE, génération locale). meta={phase,category} en GUIDED.
export async function askQuestion(sessionId, question, meta = {}) {
  const body = { question };
  if (meta.phase) body.phase = meta.phase;
  if (meta.category) body.category = meta.category;

  const { data } = await call(
    api.post(`/sessions/${sessionId}/ask`, body, { timeout: ASK_TIMEOUT_MS })
  );
  return normAnswer(data);
}

// GET /sessions/{id}/messages — historique persisté (role+content, SANS passages).
export async function getMessages(sessionId) {
  const { data } = await call(api.get(`/sessions/${sessionId}/messages`));
  return (data ?? []).map(normMessage);
}

// ───────────────────────── Santé ─────────────────────────
// GET /health — sonde de disponibilité du Backend et du LLM local (public).
export async function healthCheck() {
  const { data } = await api.get("/health");
  return {
    status: data.status,
    model: data.model,
    llmProvider: data.llm_provider ?? null,
    llmReady: data.llm_ready ?? null,
  };
}
