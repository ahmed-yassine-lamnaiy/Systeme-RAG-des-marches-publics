// fichier: frontend/src/components/ui/Spinner.jsx
import { Loader2 } from "lucide-react";
import { cn } from "../../utils/cn";

// Indicateur circulaire animé (icône lucide en rotation) pour les actions courtes.
export default function Spinner({ className, size = 18 }) {
  return (
    <Loader2
      size={size}
      aria-hidden="true"
      className={cn("animate-spin text-indigo-600 dark:text-indigo-400", className)}
    />
  );
}
