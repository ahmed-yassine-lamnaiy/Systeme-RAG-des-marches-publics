// fichier: frontend/src/hooks/useSessions.js
import { useCallback, useEffect, useMemo, useState } from "react";
import toast from "react-hot-toast";
import {
  createSession,
  deleteSession,
  listSessions,
} from "../services/api";

// Clé V2 globale au navigateur (partagée entre comptes) : supprimée au montage.
const LEGACY_ACTIVE_KEY = "rag.activeSessionId";
// SEULE donnée "métier" persistée (avec le thème), désormais propre à chaque utilisateur.
const activeKeyFor = (userId) => `rag.activeSessionId.${userId}`;

export function useSessions(userId) {
  const activeKey = useMemo(() => activeKeyFor(userId), [userId]);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(
    () => localStorage.getItem(activeKeyFor(userId)) || null
  );
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    localStorage.removeItem(LEGACY_ACTIVE_KEY);
  }, []);

  // Persiste l'id actif (ou l'efface) — jamais les messages/documents.
  const selectSession = useCallback(
    (id) => {
      setActiveSessionId(id);
      if (id) localStorage.setItem(activeKey, id);
      else localStorage.removeItem(activeKey);
    },
    [activeKey]
  );

  // Charge la liste depuis le Backend (source de vérité). null si le chargement a échoué.
  const refresh = useCallback(async () => {
    setIsLoading(true);
    try {
      const list = await listSessions();
      setSessions(list);
      return list;
    } catch (error) {
      toast.error(error.message);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Au montage : charge les sessions et valide l'id actif persisté.
  useEffect(() => {
    (async () => {
      const list = await refresh();
      if (!list) return; // échec : on ne conclut rien sur l'id persisté
      setActiveSessionId((current) => {
        // Si l'id persisté n'existe plus (session supprimée ailleurs), on le nettoie.
        if (current && !list.some((s) => s.id === current)) {
          localStorage.removeItem(activeKey);
          return null;
        }
        return current;
      });
    })();
  }, [refresh, activeKey]);

  // Crée une session puis la sélectionne (elle devient active).
  const create = useCallback(
    async (reference, mode) => {
      const ref = reference.trim();
      if (!ref) {
        toast.error("La référence du marché est obligatoire.");
        return null;
      }
      try {
        const session = await createSession(ref, mode);
        setSessions((prev) => [session, ...prev]);
        selectSession(session.id);
        toast.success(`Session « ${session.reference} » créée.`);
        return session;
      } catch (error) {
        toast.error(error.message);
        return null;
      }
    },
    [selectSession]
  );

  // Supprime une session ; si c'était l'active, bascule sur la plus récente restante.
  const remove = useCallback(
    async (sessionId) => {
      try {
        await deleteSession(sessionId);
        setSessions((prev) => {
          const next = prev.filter((s) => s.id !== sessionId);
          setActiveSessionId((current) => {
            if (current !== sessionId) return current;
            const fallback = next[0]?.id ?? null;
            if (fallback) localStorage.setItem(activeKey, fallback);
            else localStorage.removeItem(activeKey);
            return fallback;
          });
          return next;
        });
        toast.success("Session supprimée.");
      } catch (error) {
        toast.error(error.message);
      }
    },
    [activeKey]
  );

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeSessionId) ?? null,
    [sessions, activeSessionId]
  );

  return {
    sessions,
    activeSessionId,
    activeSession,
    isLoading,
    refresh,
    create,
    remove,
    selectSession,
  };
}
