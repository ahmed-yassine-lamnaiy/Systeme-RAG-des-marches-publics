// fichier: frontend/src/components/ui/Skeleton.jsx
import { cn } from "../../utils/cn";

// Bloc "squelette" animé (chargement). La largeur/hauteur se règle via className.
export default function Skeleton({ className }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "animate-pulse rounded-md bg-neutral-200 dark:bg-neutral-700",
        className
      )}
    />
  );
}
