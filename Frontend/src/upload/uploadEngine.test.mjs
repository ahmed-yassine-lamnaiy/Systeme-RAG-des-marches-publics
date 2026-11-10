// fichier: frontend/src/upload/uploadEngine.test.mjs
// Exécuter : node src/upload/uploadEngine.test.mjs   (aucune dépendance requise)
import { UploadEngine } from "./uploadEngine.js";

let passed = 0, failed = 0;
const results = [];
const ok = (name, cond, extra = "") => {
  if (cond) { passed++; results.push(`  \u2713 ${name}`); }
  else { failed++; results.push(`  \u2717 ${name} ${extra}`); }
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const fakeFile = (name, { size = 1024, type = "application/pdf", lastModified = 1 } = {}) =>
  ({ name, size, type, lastModified });

// Faux uploader instrumenté : suit concurrence, ordre, metas, sessions ; gère l'abort.
function makeUploader({ failNames = [], delay = 15 } = {}) {
  const state = { active: 0, maxActive: 0, calls: [] };
  const uploader = (sessionId, file, meta, { onProgress, signal } = {}) => {
    state.active++; state.maxActive = Math.max(state.maxActive, state.active);
    state.calls.push({ sessionId, name: file.name, meta });
    return new Promise((resolve, reject) => {
      const t = setTimeout(() => {
        onProgress?.(100); state.active--;
        if (failNames.includes(file.name)) reject(new Error("Backend 500"));
        else resolve({ documentId: `doc-${file.name}`, statut: "indexe" });
      }, delay);
      signal?.addEventListener?.("abort", () => {
        clearTimeout(t); state.active--;
        const e = new Error("canceled"); e.name = "CanceledError"; reject(e);
      });
    });
  };
  return { uploader, state };
}
const items = (e) => e.getItems();
const byName = (e, n) => items(e).find((i) => i.name === n);

async function run() {
  { // T1 — 1 PDF → success
    const { uploader } = makeUploader();
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue([{ file: fakeFile("CPS.pdf") }], { sessionId: "A" });
    await wait(60);
    ok("T1 1 PDF -> success", byName(e, "CPS.pdf")?.status === "success");
    ok("T1 documentId associe", byName(e, "CPS.pdf")?.documentId === "doc-CPS.pdf");
  }
  { // T2 — 5 PDFs → tous success
    const { uploader } = makeUploader();
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue(["a","b","c","d","e"].map((n) => ({ file: fakeFile(n + ".pdf") })), { sessionId: "A" });
    await wait(250);
    ok("T2 5 PDFs -> tous success", items(e).length === 5 && items(e).every((i) => i.status === "success"));
  }
  { // T3 — 10 PDFs, concurrence ≤ 2
    const { uploader, state } = makeUploader();
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue(Array.from({ length: 10 }, (_, i) => ({ file: fakeFile(`f${i}.pdf`) })), { sessionId: "A" });
    await wait(400);
    ok("T3 concurrency <= 2", state.maxActive <= 2, `(max=${state.maxActive})`);
    ok("T3 10 fichiers success", items(e).filter((i) => i.status === "success").length === 10);
  }
  { // T4 — un échec isolé
    const { uploader } = makeUploader({ failNames: ["bad.pdf"] });
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue([{ file: fakeFile("ok1.pdf") }, { file: fakeFile("bad.pdf") }, { file: fakeFile("ok2.pdf") }], { sessionId: "A" });
    await wait(150);
    ok("T4 echec isole", byName(e, "bad.pdf")?.status === "error");
    ok("T4 autres reussis", byName(e, "ok1.pdf")?.status === "success" && byName(e, "ok2.pdf")?.status === "success");
  }
  { // T5 — retry ne relance que le fichier échoué
    const { uploader, state } = makeUploader({ failNames: ["bad.pdf"] });
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue([{ file: fakeFile("bad.pdf") }, { file: fakeFile("ok.pdf") }], { sessionId: "A" });
    await wait(120);
    const before = state.calls.length;
    e.retry(byName(e, "bad.pdf").id);
    await wait(120);
    ok("T5 retry relance uniquement le fichier echoue", state.calls.length === before + 1, `(+${state.calls.length - before})`);
  }
  { // T6 — upload A puis "switch" B : l'item reste lié à A
    const { uploader, state } = makeUploader({ delay: 40 });
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue([{ file: fakeFile("A1.pdf") }], { sessionId: "A" });
    e.enqueue([{ file: fakeFile("B1.pdf") }], { sessionId: "B" });
    await wait(120);
    ok("T6 A1 envoye vers session A", state.calls.find((c) => c.name === "A1.pdf")?.sessionId === "A");
    ok("T6 item garde sessionId=A", byName(e, "A1.pdf")?.sessionId === "A");
  }
  { // T7 — A + B, aucun mélange
    const { uploader } = makeUploader();
    const e = new UploadEngine({ uploader, concurrency: 3 });
    e.enqueue([{ file: fakeFile("x.pdf") }], { sessionId: "A" });
    e.enqueue([{ file: fakeFile("y.pdf") }], { sessionId: "B" });
    await wait(120);
    const a = items(e).filter((i) => i.sessionId === "A");
    const b = items(e).filter((i) => i.sessionId === "B");
    ok("T7 separation A/B", a.length === 1 && b.length === 1 && a[0].name === "x.pdf" && b[0].name === "y.pdf");
  }
  { // T8/T9 — meta GUIDED transmise
    const { uploader, state } = makeUploader();
    const e = new UploadEngine({ uploader, concurrency: 2 });
    e.enqueue([{ file: fakeFile("CPS.pdf"), phase: "PREPARATION", category: "CPS" }], { sessionId: "A", mode: "GUIDED" });
    e.enqueue([{ file: fakeFile("Avis.pdf"), phase: "PUBLICATION", category: "AVIS" }], { sessionId: "A", mode: "GUIDED" });
    await wait(120);
    const c1 = state.calls.find((c) => c.name === "CPS.pdf");
    const c2 = state.calls.find((c) => c.name === "Avis.pdf");
    ok("T8 meta CPS", c1?.meta.phase === "PREPARATION" && c1?.meta.category === "CPS");
    ok("T9 meta Avis", c2?.meta.phase === "PUBLICATION" && c2?.meta.category === "AVIS");
  }
  { // T10 — "démontage" (désabonnement) pendant l'upload : le moteur continue
    const { uploader } = makeUploader({ delay: 30 });
    const e = new UploadEngine({ uploader, concurrency: 2 });
    const unsub = e.subscribe(() => {});
    e.enqueue([{ file: fakeFile("live.pdf") }], { sessionId: "A" });
    unsub();
    await wait(80);
    ok("T10 upload continue apres desabonnement", byName(e, "live.pdf")?.status === "success");
  }
  { // T11 — doublon rejeté
    const { uploader } = makeUploader({ delay: 40 });
    const e = new UploadEngine({ uploader, concurrency: 1 });
    const r1 = e.enqueue([{ file: fakeFile("dup.pdf") }], { sessionId: "A" });
    const r2 = e.enqueue([{ file: fakeFile("dup.pdf") }], { sessionId: "A" });
    ok("T11 doublon rejete", r1.accepted.length === 1 && r2.accepted.length === 0 && r2.rejected.length === 1);
    await wait(80);
  }
  { // T12 — fichiers invalides : rejet local, aucun appel Backend
    const { uploader, state } = makeUploader();
    const e = new UploadEngine({ uploader, concurrency: 2 });
    const r = e.enqueue(
      [{ file: fakeFile("note.txt", { type: "text/plain" }) }, { file: fakeFile("empty.pdf", { size: 0 }) }],
      { sessionId: "A" }
    );
    await wait(40);
    ok("T12 invalides rejetes", r.rejected.length === 2 && r.accepted.length === 0);
    ok("T12 aucun appel Backend", state.calls.length === 0);
  }
  { // Bonus — annulation en cours
    const { uploader } = makeUploader({ delay: 50 });
    const e = new UploadEngine({ uploader, concurrency: 1 });
    e.enqueue([{ file: fakeFile("cancel.pdf") }], { sessionId: "A" });
    await wait(10);
    e.cancel(byName(e, "cancel.pdf").id);
    await wait(90);
    ok("Bonus annulation -> cancelled", byName(e, "cancel.pdf")?.status === "cancelled");
  }
  { // T13 — cancelAll (déconnexion) : tout est annulé et purgé ; le moteur reste réutilisable
    const { uploader, state } = makeUploader({ delay: 50 });
    const e = new UploadEngine({ uploader, concurrency: 1 });
    e.enqueue(
      [{ file: fakeFile("u1.pdf") }, { file: fakeFile("u2.pdf") }, { file: fakeFile("u3.pdf") }],
      { sessionId: "A" }
    );
    await wait(10);
    e.cancelAll();
    const purged = items(e).length === 0;
    await wait(100);
    const oneStarted = state.calls.length === 1 && state.active === 0;
    e.enqueue([{ file: fakeFile("apres.pdf") }], { sessionId: "B" });
    await wait(100);
    const reusable = byName(e, "apres.pdf")?.status === "success" && items(e).length === 1;
    ok("T13 cancelAll purge tout, un seul envoi demarre, moteur reutilisable",
      purged && oneStarted && reusable, `(purged=${purged}, oneStarted=${oneStarted}, reusable=${reusable})`);
  }

  console.log(results.join("\n"));
  console.log(`\n${passed} passed, ${failed} failed`);
  if (failed) process.exit(1);
}
run();
