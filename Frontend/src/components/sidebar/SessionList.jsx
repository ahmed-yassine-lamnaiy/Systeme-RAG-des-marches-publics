// fichier: frontend/src/components/sidebar/SessionList.jsx
import { FileText } from "lucide-react";
import { cn } from "../../utils/cn";

// Petit badge de mode (CLASSIC neutre / GUIDED accentué).
function ModeBadge({ mode }) {
  const guided = mode === "GUIDED";
  return (
    <span
      className={cn(
        "shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
        guided
          ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
          : "bg-neutral-200 text-neutral-600 dark:bg-neutral-800 dark:text-neutral-400"
      )}
    >
      {guided ? "Guidé" : "Libre"}
    </span>
  );
}

// Liste des sessions (marchés). Item actif = aria-current. Sélection → change activeSessionId.
export default function SessionList({ sessions, activeSessionId, onSelect }) {
  if (sessions.length === 0) {
    return (
      <p className="px-2 py-3 text-sm text-neutral-500 dark:text-neutral-400">
        Aucune session pour le moment.
      </p>
    );
  }
  return (
    <ul role="list" className="flex flex-col gap-0.5">
      {sessions.map((s) => (
        <li key={s.id}>
          <button
            type="button"
            onClick={() => onSelect(s.id)}
            aria-current={s.id === activeSessionId ? "true" : undefined}
            className={cn(
              "flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
              s.id === activeSessionId
                ? "bg-neutral-200 font-medium text-neutral-900 dark:bg-neutral-800 dark:text-neutral-100"
                : "text-neutral-600 hover:bg-neutral-200/60 dark:text-neutral-300 dark:hover:bg-neutral-800/60"
            )}
          >
            <FileText size={16} aria-hidden="true" className="shrink-0 text-neutral-400" />
            <span className="min-w-0 flex-1 truncate">{s.reference}</span>
            <ModeBadge mode={s.mode} />
          </button>
        </li>
      ))}
    </ul>
  );
}
