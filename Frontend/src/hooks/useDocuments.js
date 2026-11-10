// fichier: frontend/src/hooks/useDocuments.js
import { useCallback, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { deleteDocument, listDocuments } from "../services/api";

// Documents d'UNE session. sessionId est explicite (barrière d'isolation nº 1).
export function useDocuments(sessionId) {
  const [documents, setDocuments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!sessionId) {
      setDocuments([]);
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    try {
      const list = await listDocuments(sessionId);
      setDocuments(list);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setIsLoading(false);
    }
  }, [sessionId]);

  // Charge (ou recharge) quand la session change.
  useEffect(() => {
    refresh();
  }, [refresh]);

  // Ajout optimiste après un upload réussi (dédupliqué par id : un refresh ultérieur
  // ou un doublon d'événement "indexé" ne crée pas de doublon de clé React).
  const addLocal = useCallback((doc) => {
    if (!doc?.id) return;
    setDocuments((prev) => (prev.some((d) => d.id === doc.id) ? prev : [doc, ...prev]));
  }, []);

  // Supprime un document de CETTE session.
  const remove = useCallback(
    async (documentId) => {
      try {
        await deleteDocument(sessionId, documentId);
        setDocuments((prev) => prev.filter((d) => d.id !== documentId));
        toast.success("Document supprimé.");
      } catch (error) {
        toast.error(error.message);
      }
    },
    [sessionId]
  );

  return { documents, isLoading, refresh, addLocal, remove };
}
