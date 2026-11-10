// fichier: frontend/src/components/chat/ChatArea.jsx
import { useEffect, useRef } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { MessagesSquare } from "lucide-react";
import QuestionCard from "./QuestionCard";
import AnswerCard from "./AnswerCard";
import LoadingAnimation from "./LoadingAnimation";
import Skeleton from "../ui/Skeleton";

// Flux défilant des messages d'UNE session.
// - squelette pendant le chargement de l'historique (GET /messages)
// - état vide accueillant (+ slot pour les questions suggérées)
// - auto-scroll SEULEMENT si l'utilisateur est déjà proche du bas
export default function ChatArea({ messages, isAnswering, isHistoryLoading, emptySlot }) {
  const scrollRef = useRef(null);
  const endRef = useRef(null);
  const nearBottomRef = useRef(true); // l'utilisateur est-il proche du bas ?

  // Met à jour nearBottom à chaque défilement.
  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    nearBottomRef.current = distance < 120;
  };

  // Auto-scroll uniquement si on ne dérange pas la lecture d'un message plus haut.
  useEffect(() => {
    if (nearBottomRef.current) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isAnswering]);

  if (isHistoryLoading) {
    return (
      <div className="scrollbar-thin flex-1 overflow-y-auto">
        <div className="mx-auto flex max-w-4xl flex-col gap-5 px-4 py-6">
          <Skeleton className="ml-auto h-16 w-1/2" />
          <Skeleton className="mr-auto h-24 w-2/3" />
          <Skeleton className="ml-auto h-12 w-2/5" />
        </div>
      </div>
    );
  }

  if (messages.length === 0 && !isAnswering) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-6 overflow-y-auto p-8">
        <div className="max-w-md text-center text-neutral-500 dark:text-neutral-400">
          <MessagesSquare size={40} aria-hidden="true" className="mx-auto mb-3 text-indigo-500" />
          <h2 className="mb-1 text-lg font-semibold text-neutral-800 dark:text-neutral-100">
            Posez votre première question
          </h2>
          <p>
            Téléversez les pièces de ce marché, puis interrogez leur contenu. Les réponses citent
            toujours leurs sources.
          </p>
        </div>
        {emptySlot}
      </div>
    );
  }

  return (
    <div ref={scrollRef} onScroll={onScroll} className="scrollbar-thin flex-1 overflow-y-auto">
      <div className="mx-auto flex max-w-4xl flex-col gap-5 px-4 py-6">
        <AnimatePresence initial={false}>
          {messages.map((m) => (
            <motion.div
              key={m.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25 }}
            >
              {m.role === "user" ? (
                <QuestionCard content={m.content} />
              ) : (
                <AnswerCard message={m} />
              )}
            </motion.div>
          ))}
        </AnimatePresence>
        {isAnswering && <LoadingAnimation />}
        <div ref={endRef} />
      </div>
    </div>
  );
}
