// fichier: frontend/src/upload/UploadProvider.jsx
import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useSyncExternalStore,
} from "react";
import toast from "react-hot-toast";
import { UploadEngine } from "./uploadEngine";
import { uploadDocument } from "../services/api";

const UploadContext = createContext(null);

// UN moteur d'upload PAR UTILISATEUR connecté : App le monte avec key={user.id},
// SOUS l'authentification et AU-DESSUS des Sessions.
// → les uploads survivent au changement de Session ; à la déconnexion (démontage),
//   cancelAll() annule et purge tout : rien ne passe d'un compte à l'autre.
export function UploadProvider({ children }) {
  const engineRef = useRef(null);
  if (engineRef.current === null) {
    engineRef.current = new UploadEngine({ uploader: uploadDocument });
  }

  useEffect(() => {
    const engine = engineRef.current;
    return () => engine.cancelAll();
  }, []);

  return <UploadContext.Provider value={engineRef.current}>{children}</UploadContext.Provider>;
}

export function useUploadEngine() {
  const engine = useContext(UploadContext);
  if (!engine) throw new Error("useUploadEngine doit être utilisé dans <UploadProvider>.");
  return engine;
}

// Sélecteur d'uploads pour UNE session : items filtrés + actions liées à la session.
// onIndexed(doc) est appelé quand un document de CETTE session est indexé (réconciliation liste).
export function useSessionUploads(sessionId, { mode, onIndexed } = {}) {
  const engine = useUploadEngine();

  // Abonnement tearing-free au store externe. getItems renvoie une réf stable entre mutations.
  const allItems = useSyncExternalStore(engine.subscribe, engine.getItems, engine.getItems);
  const items = useMemo(
    () => allItems.filter((it) => it.sessionId === sessionId),
    [allItems, sessionId]
  );

  // Événement "indexé" filtré par session (callback toujours à jour via ref, pas de resubscribe).
  const onIndexedRef = useRef(onIndexed);
  onIndexedRef.current = onIndexed;
  useEffect(() => {
    const unsub = engine.subscribeIndexed(({ sessionId: sid, doc }) => {
      if (sid === sessionId) onIndexedRef.current?.(doc);
    });
    return unsub;
  }, [engine, sessionId]);

  const actions = useMemo(
    () => ({
      // entries: [{ file, phase?, category? }] — sessionId/mode injectés et capturés par le moteur.
      enqueue: (entries) => {
        const { rejected } = engine.enqueue(entries, { sessionId, mode });
        rejected.forEach((r) => toast.error(`« ${r.name} » ignoré : ${r.reason}`));
      },
      retry: (id) => engine.retry(id),
      cancel: (id) => engine.cancel(id),
      remove: (id) => engine.remove(id),
      clearFinished: () => engine.clearFinished(sessionId),
    }),
    [engine, sessionId, mode]
  );

  return { items, ...actions };
}
