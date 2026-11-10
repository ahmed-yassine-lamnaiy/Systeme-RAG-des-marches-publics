// fichier: frontend/src/components/chat/MessageInput.jsx
import { SendHorizontal } from "lucide-react";
import { PHASES, COMMON_CATEGORIES } from "../../constants/guided";

// Barre de saisie de la question.
// Entrée = envoyer, Maj+Entrée = nouvelle ligne. Désactivée pendant la réponse (ask synchrone).
// En GUIDED : sélecteurs phase + catégorie (métadonnées de la question).
export default function MessageInput({
  value,
  onChange,
  onSend,
  isAnswering,
  mode,
  phase,
  category,
  onPhaseChange,
  onCategoryChange,
}) {
  const isGuided = mode === "GUIDED";
  const canSend = value.trim().length >= 3 && !isAnswering;

  const submit = (e) => {
    e.preventDefault();
    if (!canSend) return;
    onSend(value.trim());
    onChange(""); // vide le brouillon
  };

  const onKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) submit(e);
  };

  return (
    <form onSubmit={submit} className="mx-4 mb-3 flex flex-col gap-2">
      {isGuided && (
        <div className="flex flex-wrap gap-2">
          <select
            value={phase}
            onChange={(e) => onPhaseChange(e.target.value)}
            aria-label="Phase de la question"
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1.5 text-xs dark:border-neutral-700 dark:bg-neutral-900"
          >
            <option value="">Toutes phases</option>
            {PHASES.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          <input
            type="text"
            list="ask-category-suggestions"
            value={category}
            onChange={(e) => onCategoryChange(e.target.value)}
            placeholder="Catégorie (option.)"
            aria-label="Catégorie de la question"
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1.5 text-xs dark:border-neutral-700 dark:bg-neutral-900"
          />
          <datalist id="ask-category-suggestions">
            {COMMON_CATEGORIES.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </div>
      )}

      <div className="flex items-end gap-2 rounded-3xl border border-neutral-200 bg-white p-2 shadow-lg dark:border-neutral-800 dark:bg-neutral-900">
        <textarea
          rows={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Posez une question sur ce marché…"
          aria-label="Votre question"
          className="max-h-40 flex-1 resize-none bg-transparent px-2 py-2 leading-6 outline-none placeholder:text-neutral-400"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Envoyer la question"
          className="rounded-full bg-indigo-600 p-2 text-white transition-colors hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
        >
          <SendHorizontal size={18} aria-hidden="true" />
        </button>
      </div>
    </form>
  );
}
