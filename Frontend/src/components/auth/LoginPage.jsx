// fichier: frontend/src/components/auth/LoginPage.jsx
import { useState } from "react";
import { LogIn, ShieldCheck, UserPlus } from "lucide-react";
import { useAuth } from "../../auth/AuthProvider";
import ThemeToggle from "../ThemeToggle";
import Spinner from "../ui/Spinner";

// Même politique que le Backend (RegisterRequest) : vérifiée ici pour un retour immédiat,
// le Backend reste l'arbitre.
const USERNAME_PATTERN = /^[A-Za-z0-9._-]{3,32}$/;
const PASSWORD_MIN = 8;
const PASSWORD_MAX = 128;

const inputClass =
  "w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm text-neutral-900 placeholder:text-neutral-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-100";
const labelClass = "mb-1 block text-sm font-medium text-neutral-700 dark:text-neutral-300";

// Écran de connexion / création de compte (affiché tant qu'aucun utilisateur n'est connecté).
export default function LoginPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const isRegister = mode === "register";

  const switchMode = () => {
    setMode(isRegister ? "login" : "register");
    setPassword("");
    setConfirm("");
    setError("");
  };

  const validate = () => {
    const name = username.trim();
    if (!name || !password) return "Nom d'utilisateur et mot de passe obligatoires.";
    if (!isRegister) return "";
    if (!USERNAME_PATTERN.test(name))
      return "Nom d'utilisateur : 3 à 32 caractères (lettres, chiffres, « . », « _ », « - »).";
    if (password.length < PASSWORD_MIN || password.length > PASSWORD_MAX)
      return `Le mot de passe doit contenir entre ${PASSWORD_MIN} et ${PASSWORD_MAX} caractères.`;
    if (password !== confirm) return "Les deux mots de passe ne correspondent pas.";
    return "";
  };

  const submit = async (e) => {
    e.preventDefault();
    if (submitting) return;
    const problem = validate();
    if (problem) {
      setError(problem);
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      // Succès : AuthProvider passe à "authenticated" et ce composant est démonté.
      if (isRegister) await register(username.trim(), password);
      else await login(username.trim(), password);
    } catch (err) {
      setError(err.message);
      setPassword("");
      setConfirm("");
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-neutral-50 text-neutral-900 dark:bg-neutral-950 dark:text-neutral-100">
      <div className="flex justify-end p-4">
        <ThemeToggle />
      </div>

      <main className="flex flex-1 items-center justify-center px-4 pb-16">
        <div className="w-full max-w-sm">
          <div className="mb-6 text-center">
            <ShieldCheck size={40} aria-hidden="true" className="mx-auto mb-3 text-indigo-500" />
            <h1 className="text-xl font-semibold">Assistant Marchés Publics</h1>
            <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-400">
              {isRegister
                ? "Créez votre compte pour accéder à vos marchés."
                : "Connectez-vous pour accéder à vos marchés."}
            </p>
          </div>

          <form
            onSubmit={submit}
            noValidate
            className="flex flex-col gap-4 rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
          >
            <div>
              <label htmlFor="auth-username" className={labelClass}>
                Nom d'utilisateur
              </label>
              <input
                id="auth-username"
                type="text"
                autoComplete="username"
                autoFocus
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="auth-password" className={labelClass}>
                Mot de passe
              </label>
              <input
                id="auth-password"
                type="password"
                autoComplete={isRegister ? "new-password" : "current-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={inputClass}
              />
              {isRegister && (
                <p className="mt-1 text-xs text-neutral-400">
                  {PASSWORD_MIN} caractères minimum.
                </p>
              )}
            </div>

            {isRegister && (
              <div>
                <label htmlFor="auth-confirm" className={labelClass}>
                  Confirmer le mot de passe
                </label>
                <input
                  id="auth-confirm"
                  type="password"
                  autoComplete="new-password"
                  value={confirm}
                  onChange={(e) => setConfirm(e.target.value)}
                  className={inputClass}
                />
              </div>
            )}

            {error && (
              <p
                role="alert"
                className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300"
              >
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
            >
              {submitting ? (
                <Spinner size={16} className="text-white" />
              ) : isRegister ? (
                <UserPlus size={16} aria-hidden="true" />
              ) : (
                <LogIn size={16} aria-hidden="true" />
              )}
              {isRegister ? "Créer le compte" : "Se connecter"}
            </button>
          </form>

          <p className="mt-4 text-center text-sm text-neutral-500 dark:text-neutral-400">
            {isRegister ? "Déjà un compte ?" : "Pas encore de compte ?"}{" "}
            <button
              type="button"
              onClick={switchMode}
              className="font-medium text-indigo-600 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-indigo-400"
            >
              {isRegister ? "Se connecter" : "Créer un compte"}
            </button>
          </p>
        </div>
      </main>
    </div>
  );
}
