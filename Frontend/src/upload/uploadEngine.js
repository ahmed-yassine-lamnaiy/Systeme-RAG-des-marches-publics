// fichier: frontend/src/upload/uploadEngine.js
// (remplace l'ancien hooks/useUpload.js — voir l'audit §22 de Frontend_V2 pour le "pourquoi")

// Limite de requêtes simultanées (héritée de l'implémentation initiale : 2).
export const MAX_CONCURRENT_UPLOADS = 2;
// Taille max côté client — À ALIGNER avec la limite réelle du Backend V2.
// (mettre à null pour désactiver si le Backend n'impose pas de limite)
export const MAX_FILE_SIZE_MB = 50;

let _seq = 0;
const nextId = () => `up-${Date.now()}-${_seq++}`;
const keyOf = (sessionId, f) => `${sessionId}::${f.name}::${f.size}::${f.lastModified}`;

// Moteur d'upload IMPÉRATIF.
// - La file (Map `_byId` + tableau `_queue`) est la SOURCE DE VÉRITÉ opérationnelle,
//   INDÉPENDANTE du cycle de rendu React → aucune course "setState puis lecture d'une ref".
// - L'UI s'abonne via useSyncExternalStore (snapshot immuable, référence stable entre mutations).
// - `uploader` est injecté (par défaut api.uploadDocument, via le Provider) → 100 % testable.
export class UploadEngine {
  constructor({ uploader, concurrency = MAX_CONCURRENT_UPLOADS } = {}) {
    if (typeof uploader !== "function") throw new Error("UploadEngine: 'uploader' est requis.");
    this._uploader = uploader;
    this._concurrency = concurrency;
    this._byId = new Map();        // id -> item (vérité opérationnelle, mutable)
    this._queue = [];              // ids "queued" en attente
    this._controllers = new Map(); // id -> AbortController
    this._active = 0;              // nb d'uploads en cours
    this._snapshot = [];           // copie immuable pour l'UI (réf. stable entre mutations)
    this._listeners = new Set();       // abonnés UI (useSyncExternalStore)
    this._indexedListeners = new Set(); // abonnés "document indexé"
  }

  // ---- Abonnement UI (useSyncExternalStore) ----
  subscribe = (listener) => {
    this._listeners.add(listener);
    return () => this._listeners.delete(listener);
  };
  getItems = () => this._snapshot;

  // ---- Abonnement "document indexé" (réconciliation de la liste de documents) ----
  subscribeIndexed = (listener) => {
    this._indexedListeners.add(listener);
    return () => this._indexedListeners.delete(listener);
  };

  _emit() {
    this._snapshot = Array.from(this._byId.values()); // nouvelle réf → l'UI se met à jour
    this._listeners.forEach((l) => l());
  }

  _patch(id, changes) {
    const item = this._byId.get(id);
    if (!item) return;
    Object.assign(item, changes);
    this._emit();
  }

  // ---- Validation locale (AVANT tout appel HTTP) ----
  _validate(file) {
    const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name || "");
    if (!isPdf) return "Format non supporté (PDF uniquement).";
    if (!file.size) return "Fichier vide.";
    if (MAX_FILE_SIZE_MB && file.size > MAX_FILE_SIZE_MB * 1024 * 1024)
      return `Fichier trop volumineux (max ${MAX_FILE_SIZE_MB} Mo).`;
    return null;
  }

  // Un doublon = même (nom+taille+date) DÉJÀ actif (queued/uploading) dans la MÊME session.
  _isActiveDuplicate(sessionId, key) {
    for (const it of this._byId.values()) {
      if (
        it.sessionId === sessionId &&
        it.dedupeKey === key &&
        (it.status === "queued" || it.status === "uploading")
      )
        return true;
    }
    return false;
  }

  // Ajoute des fichiers. entries: [{ file, phase?, category? }] ; ctx: { sessionId, mode }.
  // ⚠️ sessionId / phase / category sont CAPTURÉS ICI et ne sont plus jamais relus d'un state global.
  enqueue(entries, ctx) {
    const accepted = [];
    const rejected = [];
    for (const entry of entries) {
      const file = entry?.file;
      if (!file) continue;
      const reason = this._validate(file);
      if (reason) {
        rejected.push({ name: file.name || "fichier", reason });
        continue;
      }
      const key = keyOf(ctx.sessionId, file);
      if (this._isActiveDuplicate(ctx.sessionId, key)) {
        rejected.push({ name: file.name, reason: "Déjà en cours dans cette session." });
        continue;
      }
      const item = {
        id: nextId(),
        file,
        name: file.name,
        size: file.size,
        type: file.type,
        lastModified: file.lastModified,
        sessionId: ctx.sessionId, // CAPTURÉ — immuable pour tout le cycle de vie
        mode: ctx.mode ?? null,
        phase: entry.phase || null,
        category: entry.category || null,
        status: "queued", // queued | uploading | success | error | cancelled
        progress: 0,
        error: null,
        documentId: null,
        statut: null, // statut d'indexation renvoyé par le Backend
        dedupeKey: key,
      };
      this._byId.set(item.id, item);
      this._queue.push(item.id);
      accepted.push(item);
    }
    if (accepted.length) this._emit();
    this._drain();
    return { accepted, rejected };
  }

  _drain() {
    while (this._active < this._concurrency && this._queue.length > 0) {
      const id = this._queue.shift();
      const item = this._byId.get(id);
      if (!item || item.status !== "queued") continue;
      this._start(item);
    }
  }

  _start(item) {
    this._active += 1;
    const controller = new AbortController();
    this._controllers.set(item.id, controller);
    this._patch(item.id, { status: "uploading", progress: 0, error: null });

    Promise.resolve(
      this._uploader(
        item.sessionId, // ← toujours la session d'ORIGINE (jamais l'active courante)
        item.file,
        { phase: item.phase || undefined, category: item.category || undefined },
        { signal: controller.signal, onProgress: (p) => this._patch(item.id, { progress: p }) }
      )
    )
      .then((res) => {
        this._patch(item.id, {
          status: "success",
          progress: 100,
          documentId: res?.documentId ?? null,
          statut: res?.statut ?? null,
        });
        this._indexedListeners.forEach((l) =>
          l({
            sessionId: item.sessionId,
            doc: {
              id: res?.documentId ?? null,
              filename: item.name,
              statut: res?.statut ?? null,
              nbPages: null,
              phase: item.phase || null,
              category: item.category || null,
            },
          })
        );
      })
      .catch((err) => {
        // Annulation volontaire ≠ échec réseau/Backend.
        if (controller.signal.aborted) this._patch(item.id, { status: "cancelled", error: null });
        else this._patch(item.id, { status: "error", error: err?.message || "Échec de l'upload." });
      })
      .finally(() => {
        this._controllers.delete(item.id);
        this._active -= 1;
        this._drain(); // libère un créneau → démarre le suivant
      });
  }

  // Relance UNIQUEMENT le fichier concerné (même session/phase/category/fichier).
  retry(id) {
    const item = this._byId.get(id);
    if (!item || (item.status !== "error" && item.status !== "cancelled")) return;
    Object.assign(item, { status: "queued", progress: 0, error: null });
    this._queue.push(id);
    this._emit();
    this._drain();
  }

  cancel(id) {
    const item = this._byId.get(id);
    if (!item) return;
    if (item.status === "uploading") this._controllers.get(id)?.abort(); // → catch → cancelled
    else if (item.status === "queued") {
      this._queue = this._queue.filter((q) => q !== id);
      this._patch(id, { status: "cancelled" });
    }
  }

  remove(id) {
    const item = this._byId.get(id);
    if (!item) return;
    if (item.status === "uploading") this._controllers.get(id)?.abort();
    this._queue = this._queue.filter((q) => q !== id);
    this._controllers.delete(id);
    this._byId.delete(id);
    this._emit();
  }

  clearFinished(sessionId) {
    for (const it of Array.from(this._byId.values())) {
      const scoped = sessionId ? it.sessionId === sessionId : true;
      if (scoped && (it.status === "success" || it.status === "cancelled")) this._byId.delete(it.id);
    }
    this._emit();
  }

  // Annule + purge tous les uploads d'une session (ex: session supprimée) → aucun orphelin.
  cancelSession(sessionId) {
    for (const it of Array.from(this._byId.values())) {
      if (it.sessionId !== sessionId) continue;
      if (it.status === "uploading") this._controllers.get(it.id)?.abort();
      this._queue = this._queue.filter((q) => q !== it.id);
      this._controllers.delete(it.id);
      this._byId.delete(it.id);
    }
    this._emit();
  }

  // Déconnexion : annule et purge TOUS les uploads -> aucun fichier ne survit au changement d'utilisateur.
  cancelAll() {
    for (const controller of this._controllers.values()) controller.abort();
    this._queue = [];
    this._controllers.clear();
    this._byId.clear();
    this._emit();
  }
}
