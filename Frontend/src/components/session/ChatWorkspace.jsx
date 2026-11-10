// fichier: frontend/src/components/session/ChatWorkspace.jsx
import { useState } from "react";
import Header from "../layout/Header";
import DocumentsDrawer from "../documents/DocumentsDrawer";
import ChatArea from "../chat/ChatArea";
import MessageInput from "../chat/MessageInput";
import SuggestedQuestions from "../chat/SuggestedQuestions";
import { useDocuments } from "../../hooks/useDocuments";
import { useChat } from "../../hooks/useChat";
import { useSessionUploads } from "../../upload/UploadProvider";

// Racine d'UNE session. Montée avec key={session.id} par App → tout l'état ci-dessous
// est recréé à chaque changement de session (isolation, barrière nº 2).
export default function ChatWorkspace({ session, onDeleteSession, onToggleSidebar }) {
  // Hooks SCOPRÉS par session.id (barrière nº 1).
  const documents = useDocuments(session.id);
  const chat = useChat(session.id);

  // Uploads : sélecteur session-scoped du moteur GLOBAL (au-dessus des sessions).
  // Les uploads en cours survivent au changement de session ; onIndexed réconcilie la liste.
  const upload = useSessionUploads(session.id, {
    mode: session.mode,
    onIndexed: documents.addLocal,
  });

  // État LOCAL à la session (jeté au remontage).
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [askPhase, setAskPhase] = useState("");
  const [askCategory, setAskCategory] = useState("");

  const handleSend = (question) => {
    const meta = {};
    if (session.mode === "GUIDED") {
      if (askPhase) meta.phase = askPhase;
      if (askCategory) meta.category = askCategory;
    }
    chat.ask(question, meta);
  };

  const openDocuments = () => {
    setDrawerOpen(true);
    documents.refresh(); // recharge la liste autoritative à l'ouverture
  };

  return (
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <Header
        session={session}
        docCount={documents.documents.length}
        onOpenDocuments={openDocuments}
        onToggleSidebar={onToggleSidebar}
        onDeleteSession={onDeleteSession}
      />

      <ChatArea
        messages={chat.messages}
        isAnswering={chat.isLoading}
        isHistoryLoading={chat.isHistoryLoading}
        emptySlot={
          <SuggestedQuestions mode={session.mode} phase={askPhase} onPick={setDraft} />
        }
      />

      <MessageInput
        value={draft}
        onChange={setDraft}
        onSend={handleSend}
        isAnswering={chat.isLoading}
        mode={session.mode}
        phase={askPhase}
        category={askCategory}
        onPhaseChange={setAskPhase}
        onCategoryChange={setAskCategory}
      />

      <DocumentsDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        mode={session.mode}
        documents={documents.documents}
        isLoading={documents.isLoading}
        onDeleteDocument={documents.remove}
        upload={upload}
      />
    </div>
  );
}
