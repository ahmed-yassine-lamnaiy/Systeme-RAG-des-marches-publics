// fichier: frontend/src/components/chat/AnswerCard.jsx
import { AlertTriangle, HelpCircle } from "lucide-react";
import MarkdownRenderer from "./MarkdownRenderer";
import CitationChip from "./CitationChip";

// Réponse de l'assistant : Markdown + pastilles de source (ou message d'erreur).
// Gère 3 cas : erreur / message d'historique (sans passages) / réponse live (avec passages).
export default function AnswerCard({ message }) {
  const { content, passages = [], answered, error } = message;

  return (
    <article className="mr-auto max-w-3xl" aria-label="Réponse de l'assistant">
      <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-neutral-400">
        Réponse de l'assistant
      </span>
      <div className="rounded-2xl rounded-tl-sm border border-neutral-200 bg-white px-4 py-3 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
        {error ? (
          <p className="flex items-center gap-2 text-red-600 dark:text-red-400" role="alert">
            <AlertTriangle size={16} aria-hidden="true" /> {error}
          </p>
        ) : answered === false ? (
          // Le Backend n'a rien trouvé : on n'invente aucune source.
          <p className="flex items-center gap-2 text-neutral-600 dark:text-neutral-300">
            <HelpCircle size={16} aria-hidden="true" className="shrink-0 text-amber-500" />
            <span>
              Je ne sais pas : aucune information pertinente n'a été trouvée dans les documents de ce marché.
            </span>
          </p>
        ) : (
          <>
            <MarkdownRenderer>{content}</MarkdownRenderer>
            {passages.length > 0 && (
              <footer
                aria-label="Sources citées"
                className="mt-3 flex flex-wrap gap-2 border-t border-dashed border-neutral-200 pt-3 dark:border-neutral-800"
              >
                {passages.map((p, i) => (
                  <CitationChip key={`${p.fichier}-${p.page}-${i}`} passage={p} />
                ))}
              </footer>
            )}
          </>
        )}
      </div>
    </article>
  );
}
