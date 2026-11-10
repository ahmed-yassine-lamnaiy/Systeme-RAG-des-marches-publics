// fichier: frontend/src/components/chat/QuestionCard.jsx
// Question de l'utilisateur (bulle alignée à droite).
export default function QuestionCard({ content }) {
  return (
    <article className="ml-auto max-w-2xl" aria-label="Votre question">
      <span className="mb-1 block text-right text-xs font-semibold uppercase tracking-wide text-neutral-400">
        Votre question
      </span>
      <div className="whitespace-pre-wrap rounded-2xl rounded-tr-sm border border-indigo-100 bg-indigo-50 px-4 py-3 text-neutral-900 dark:border-indigo-950 dark:bg-indigo-950/40 dark:text-neutral-100">
        {content}
      </div>
    </article>
  );
}
