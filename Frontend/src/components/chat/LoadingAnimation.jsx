// fichier: frontend/src/components/chat/LoadingAnimation.jsx
import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";
import Skeleton from "../ui/Skeleton";

// État "génération en cours" : éclat animé (framer-motion) + lignes skeleton.
export default function LoadingAnimation() {
  return (
    <article
      className="mr-auto max-w-3xl"
      aria-live="polite"
      aria-busy="true"
      aria-label="Génération de la réponse en cours"
    >
      <span className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-neutral-400">
        <motion.span
          animate={{ scale: [1, 1.25, 1], opacity: [0.6, 1, 0.6] }}
          transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut" }}
          className="text-indigo-500"
        >
          <Sparkles size={14} aria-hidden="true" />
        </motion.span>
        Génération de la réponse…
      </span>
      <div className="space-y-2 rounded-2xl rounded-tl-sm border border-neutral-200 bg-white px-4 py-4 dark:border-neutral-800 dark:bg-neutral-900">
        <Skeleton className="h-3 w-11/12" />
        <Skeleton className="h-3 w-4/5" />
        <Skeleton className="h-3 w-3/5" />
      </div>
    </article>
  );
}
