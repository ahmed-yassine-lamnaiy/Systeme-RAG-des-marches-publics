// fichier: frontend/src/App.jsx
import { useState } from "react";
import { Toaster } from "react-hot-toast";
import { PanelLeft, MessagesSquare } from "lucide-react";
import Sidebar from "./components/sidebar/Sidebar";
import ChatWorkspace from "./components/session/ChatWorkspace";
import ThemeToggle from "./components/ThemeToggle";
import LoginPage from "./components/auth/LoginPage";
import Spinner from "./components/ui/Spinner";
import { useAuth } from "./auth/AuthProvider";
import { useSessions } from "./hooks/useSessions";
import { UploadProvider, useUploadEngine } from "./upload/UploadProvider";

// Garde d'authentification : vérification du jeton -> écran de connexion -> espace utilisateur.
export default function App() {
  const { status, user, logout } = useAuth();

  let content;
  if (status === "checking") {
    content = <FullScreenSpinner />;
  } else if (status === "authenticated" && user) {
    content = (
      // key={user.id} : changer d'utilisateur DÉMONTE tout (moteur d'upload, sessions, chat).
      <UploadProvider key={user.id}>
        <AuthenticatedApp user={user} onLogout={logout} />
      </UploadProvider>
    );
  } else {
    content = <LoginPage />;
  }

  return (
    <>
      {content}
      <Toaster
        position="top-right"
        toastOptions={{ className: "dark:!bg-neutral-800 dark:!text-neutral-100" }}
      />
    </>
  );
}

// Espace d'UN utilisateur connecté (corps de l'App V2, scopé par user.id).
function AuthenticatedApp({ user, onLogout }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { sessions, activeSessionId, activeSession, isLoading, create, remove, selectSession } =
    useSessions(user.id);
  const engine = useUploadEngine();

  const toggleSidebar = () => setSidebarOpen((v) => !v);

  // Supprimer une session : on annule d'abord ses uploads en cours (aucun orphelin/404),
  // puis on supprime la session côté Backend.
  const handleDeleteSession = (id) => {
    engine.cancelSession(id);
    remove(id);
  };

  return (
    <div className="flex h-screen overflow-hidden bg-neutral-50 text-neutral-900 dark:bg-neutral-950 dark:text-neutral-100">
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        sessions={sessions}
        activeSessionId={activeSessionId}
        isLoading={isLoading}
        onSelect={selectSession}
        onCreate={create}
        user={user}
        onLogout={onLogout}
      />

      <main className="flex min-w-0 flex-1 flex-col">
        {activeSession ? (
          // key={activeSession.id} → remontage complet au changement de session (isolation).
          <ChatWorkspace
            key={activeSession.id}
            session={activeSession}
            onDeleteSession={handleDeleteSession}
            onToggleSidebar={toggleSidebar}
          />
        ) : (
          <EmptyState onToggleSidebar={toggleSidebar} hasSessions={sessions.length > 0} />
        )}
      </main>
    </div>
  );
}

// Vérification du jeton en cours (après un rechargement de page).
function FullScreenSpinner() {
  return (
    <div
      role="status"
      aria-label="Vérification de la connexion"
      className="flex h-screen items-center justify-center bg-neutral-50 dark:bg-neutral-950"
    >
      <Spinner size={28} />
    </div>
  );
}

// État affiché quand aucune session n'est active.
function EmptyState({ onToggleSidebar, hasSessions }) {
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-neutral-200 bg-white px-4 py-3 dark:border-neutral-800 dark:bg-neutral-900">
        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label="Afficher/masquer la liste des sessions"
          className="rounded-lg p-2 text-neutral-500 hover:bg-neutral-100 dark:hover:bg-neutral-800 md:hidden"
        >
          <PanelLeft size={18} aria-hidden="true" />
        </button>
        <span className="text-base font-semibold">Assistant Marchés Publics</span>
        <ThemeToggle />
      </header>
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="max-w-md text-center text-neutral-500 dark:text-neutral-400">
          <MessagesSquare size={44} aria-hidden="true" className="mx-auto mb-3 text-indigo-500" />
          <h2 className="mb-1 text-lg font-semibold text-neutral-800 dark:text-neutral-100">
            {hasSessions ? "Sélectionnez une session" : "Bienvenue"}
          </h2>
          <p>
            {hasSessions
              ? "Choisissez un marché dans la liste de gauche, ou créez-en un nouveau."
              : "Créez votre première session (un marché public) depuis « + Nouvelle session » pour commencer."}
          </p>
        </div>
      </div>
    </div>
  );
}
