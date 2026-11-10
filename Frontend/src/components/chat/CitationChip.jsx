// fichier: frontend/src/components/chat/CitationChip.jsx
import { FileText } from "lucide-react";

// Pastille de source (passage NORMALISÉ V2 : { fichier, page, elementType, score }).
// Affiche « fichier · p.X » ; type de bloc et score en info-bulle.
export default function CitationChip({ passage }) {
  const { fichier, page, elementType, score } = passage;
  const title = [
    elementType ? `Type : ${elementType}` : null,
    score != null ? `Score : ${score.toFixed(2)}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <span
      title={title || undefined}
      className="inline-flex items-center gap-1.5 rounded-full border border-neutral-200 bg-neutral-100 px-2.5 py-1 text-xs text-neutral-600 dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-300"
    >
      <FileText size={14} aria-hidden="true" className="shrink-0" />
      <span className="font-medium text-neutral-800 dark:text-neutral-100">
        {fichier}
        {page != null ? ` · p.${page}` : ""}
      </span>
    </span>
  );
}
