// fichier: frontend/src/components/chat/SuggestedQuestions.jsx
import { Lightbulb } from "lucide-react";
import { getSuggestions } from "../../constants/guided";

// Questions suggérées selon le mode (CLASSIC = générales, GUIDED = par phase).
// Affichées quand la conversation est vide, pour amorcer l'échange.
export default function SuggestedQuestions({ mode, phase, onPick }) {
  const suggestions = getSuggestions(mode, phase);
  if (suggestions.length === 0) return null;

  return (
    <div className="mx-auto w-full max-w-4xl px-4">
      <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-neutral-400">
        <Lightbulb size={14} aria-hidden="true" className="text-amber-500" />
        Questions suggérées
      </p>
      <div className="flex flex-wrap gap-2">
        {suggestions.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => onPick(q)}
            className="rounded-full border border-neutral-200 bg-white px-3 py-1.5 text-left text-sm text-neutral-700 transition-colors hover:border-indigo-400 hover:bg-indigo-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-300 dark:hover:bg-indigo-950/40"
          >
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}
