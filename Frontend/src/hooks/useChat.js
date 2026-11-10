// fichier: frontend/src/hooks/useChat.js
import { useCallback, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { askQuestion, getMessages } from "../services/api";

let _seq = 0;
const nextId = () => `msg-${Date.now()}-${_seq++}`;

// Conversation d'UNE session : historique persisté (GET /messages) + question live (ask).
export function useChat(sessionId) {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false); // réponse en cours (ask)
  const [isHistoryLoading, setIsHistoryLoading] = useState(true);

  // Charge l'historique depuis le Backend (source de vérité).
  // ⚠️ Les messages persistés n'ont QUE role+content (pas de passages).
  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!sessionId) {
        setMessages([]);
        setIsHistoryLoading(false);
        return;
      }
      setIsHistoryLoading(true);
      try {
        const history = await getMessages(sessionId);
        if (cancelled) return;
        setMessages(
          history.map((m) => ({
            id: m.id ?? nextId(),
            role: m.role,
            content: m.content,
            fromHistory: true, // → pas de passages/score disponibles
          }))
        );
      } catch (error) {
        if (!cancelled) toast.error(error.message);
      } finally {
        if (!cancelled) setIsHistoryLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  // Pose une question (SYNCHRONE). meta = { phase, category } en GUIDED.
  const ask = useCallback(
    async (question, meta = {}) => {
      const q = question.trim();
      if (!q || isLoading || !sessionId) return;

      // 1) Affiche immédiatement la question (feedback instantané).
      setMessages((prev) => [...prev, { id: nextId(), role: "user", content: q }]);
      setIsLoading(true);
      try {
        // 2) Réponse complète du Backend (pas de streaming).
        const data = await askQuestion(sessionId, q, meta);
        setMessages((prev) => [
          ...prev,
          {
            id: nextId(),
            role: "assistant",
            content: data.reponse,
            passages: data.passages, // disponibles UNIQUEMENT en live
            answered: data.estRepondu,
            confidence: data.scoreConfiance,
          },
        ]);
      } catch (error) {
        // 3) Échec : toast + message d'erreur dans le fil (non bloquant).
        toast.error(error.message);
        setMessages((prev) => [
          ...prev,
          { id: nextId(), role: "assistant", content: "", error: error.message },
        ]);
      } finally {
        setIsLoading(false);
      }
    },
    [sessionId, isLoading]
  );

  return { messages, isLoading, isHistoryLoading, ask };
}
