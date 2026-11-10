// fichier: frontend/src/components/documents/DocumentItem.jsx
import { useState } from "react";
import { FileText, Trash2, Check, X } from "lucide-react";
import { cn } from "../../utils/cn";

// Une ligne document : nom + statut + pages + phase/catégorie, avec suppression en deux temps.
export default function DocumentItem({ document, onDelete }) {
  const { id, filename, statut, nbPages, phase, category } = document;
  const [confirming, setConfirming] = useState(false);

  const indexed = statut === "indexe";

  return (
    <li className="flex items-center gap-2.5 rounded-lg border border-neutral-200 px-3 py-2 dark:border-neutral-800">
      <FileText size={18} aria-hidden="true" className="shrink-0 text-neutral-400" />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium" title={filename}>
          {filename}
        </p>
        <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-neutral-400">
          <span
            className={cn(
              "rounded-full px-1.5 py-0.5 font-medium",
              indexed
                ? "bg-green-100 text-green-700 dark:bg-green-950 dark:text-green-300"
                : "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
            )}
          >
            {indexed ? "Indexé" : statut}
          </span>
          {nbPages != null && <span>{nbPages} p.</span>}
          {phase && <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">{phase}</span>}
          {category && <span className="rounded bg-neutral-200 px-1.5 py-0.5 text-neutral-600 dark:bg-neutral-800 dark:text-neutral-300">{category}</span>}
        </div>
      </div>

      {/* Suppression en deux temps : corbeille → confirmer/annuler */}
      {confirming ? (
        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={() => {
              setConfirming(false);
              onDelete(id);
            }}
            aria-label={`Confirmer la suppression de ${filename}`}
            className="rounded p-1.5 text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
          >
            <Check size={16} aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setConfirming(false)}
            aria-label="Annuler la suppression"
            className="rounded p-1.5 text-neutral-500 hover:bg-neutral-100 dark:hover:bg-neutral-800"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setConfirming(true)}
          aria-label={`Supprimer ${filename}`}
          title="Supprimer"
          className="shrink-0 rounded p-1.5 text-neutral-400 hover:bg-neutral-100 hover:text-red-600 dark:hover:bg-neutral-800"
        >
          <Trash2 size={16} aria-hidden="true" />
        </button>
      )}
    </li>
  );
}
