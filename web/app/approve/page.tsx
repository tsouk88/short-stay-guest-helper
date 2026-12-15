"use client";

import { useCallback, useEffect, useState } from "react";

// The host's review page. Reads GET /messages (status awaiting_approval) and
// sends POST /decision. It never writes to the database itself.

type Pending = {
  id: string;
  property_id: string;
  body: string;
  draft: string | null;
  sender_ref: string;
  created_at: string;
  // Filled by the worker's translate_for_owner node. Null on messages written
  // before translation existed, which are shown as before.
  guest_language: string | null;
  body_el: string | null;
  draft_el: string | null;
  // Links, phone numbers and amounts in the draft that are not in the property
  // notes (graph check_draft node). Empty when the check found nothing; null on
  // rows written before the check existed.
  checklist: string[] | null;
  // True when the model judged the guest's message unrelated to the stay
  // (coding, jokes, general questions); the draft is then a polite refusal.
  off_topic: boolean | null;
};

const POLL_MS = 5000;

// The host reads and writes Greek. A message needs translation when the guest
// wrote in any other language (Greeklish comes back as "el").
function isForeign(item: Pending) {
  return item.guest_language !== null && item.guest_language !== "el";
}

// The text the host sees in the box before touching it: the Greek translation
// of the draft for a foreign guest, the draft itself otherwise.
function startText(item: Pending) {
  return (isForeign(item) ? item.draft_el : item.draft) ?? "";
}

export default function ApprovePage() {
  const [items, setItems] = useState<Pending[]>([]);
  // The host's edits live apart from the list, keyed by message id, so the
  // periodic refresh never overwrites text the host is typing.
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await fetch("/api/messages", { cache: "no-store" });
      if (!res.ok) throw new Error(String(res.status));
      // Newest first, so a message that just arrived is at the top of the page.
      const list: Pending[] = await res.json();
      list.sort((a, b) => b.created_at.localeCompare(a.created_at));
      setItems(list);
      setLoadError(null);
    } catch {
      setLoadError("Could not load messages. Is uvicorn running?");
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [load]);

  async function decide(item: Pending, choice: "approve" | "handoff") {
    const text = edits[item.id];
    const edited = choice === "approve" && text !== undefined && text !== startText(item);
    const payload = {
      id: item.id,
      decision: edited ? "edit" : choice,
      edited_body: edited ? text : null,
    };

    setBusy(item.id);
    setNotes((n) => ({ ...n, [item.id]: "" }));
    try {
      const res = await fetch("/api/decision", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        setItems((list) => list.filter((i) => i.id !== item.id));
        // Forget the edit. Once the edit loop exists, the same message comes
        // back for a second approval, and an old edit would make it look changed.
        setEdits((m) => {
          const next = { ...m };
          delete next[item.id];
          return next;
        });
        return;
      }
      const body = await res.json().catch(() => ({}));
      const detail = typeof body.detail === "string" ? body.detail : "";
      const why =
        res.status === 409
          ? "Already decided elsewhere. Refreshing."
          : `The API answered ${res.status}. ${detail}`;
      setNotes((n) => ({ ...n, [item.id]: why }));
      if (res.status === 409) load();
    } catch {
      setNotes((n) => ({ ...n, [item.id]: "Could not reach the API." }));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div>
      <div className="flex items-baseline justify-between">
        <h1 className="text-2xl font-semibold">Waiting for your approval</h1>
        <span className="text-sm text-stone-500">{items.length} pending</span>
      </div>
      <p className="mt-1 text-sm text-stone-500">
        Approve the draft as it is, change the text and send your version, or hand it off: the guest is told you will reply yourself, and you answer later from Telegram.
      </p>

      {loadError && <p className="mt-6 text-sm text-red-700">{loadError}</p>}

      {!loadError && items.length === 0 && (
        <p className="mt-10 text-stone-500">Nothing waiting. New drafts appear here on their own.</p>
      )}

      <div className="mt-8 space-y-6">
        {items.map((item) => {
          const foreign = isForeign(item);
          const text = edits[item.id] ?? startText(item);
          const changed = edits[item.id] !== undefined && edits[item.id] !== startText(item);
          const empty = text.trim() === "";
          const flagged = item.checklist ?? [];
          return (
            <article key={item.id} className="rounded-lg border border-stone-200 bg-white p-5">
              <header className="flex flex-wrap gap-x-3 text-sm text-stone-500">
                <span className="font-medium text-stone-800">{item.sender_ref}</span>
                <span>{item.property_id}</span>
                <span>{new Date(item.created_at).toLocaleString()}</span>
              </header>

              {foreign ? (
                <div className="mt-3 grid gap-4 sm:grid-cols-2">
                  <div>
                    <span className="text-xs font-medium uppercase tracking-wide text-stone-500">
                      Guest wrote ({item.guest_language})
                    </span>
                    <p className="mt-1 whitespace-pre-wrap">{item.body}</p>
                  </div>
                  <div>
                    <span className="text-xs font-medium uppercase tracking-wide text-stone-500">
                      In Greek
                    </span>
                    <p className="mt-1 whitespace-pre-wrap">{item.body_el}</p>
                  </div>
                </div>
              ) : (
                <p className="mt-3 whitespace-pre-wrap">{item.body}</p>
              )}

              {item.off_topic && (
                <div className="mt-4 rounded-md border border-sky-300 bg-sky-50 p-3 text-sm text-sky-900">
                  <p className="font-medium">This message looks unrelated to the stay.</p>
                  <p className="mt-1">
                    The draft below politely declines it. If the guest really is asking about the stay,
                    write your own reply instead.
                  </p>
                </div>
              )}

              {flagged.length > 0 && (
                <div className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
                  <p className="font-medium">
                    The draft contains things that are not in your property notes. Check them before
                    approving:
                  </p>
                  <ul className="mt-1 list-disc pl-5">
                    {flagged.map((f) => (
                      <li key={f} className="font-mono">
                        {f}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {foreign && (
                <div className="mt-4 rounded-md bg-stone-50 p-3">
                  <span className="text-xs font-medium uppercase tracking-wide text-stone-500">
                    Will be sent to the guest ({item.guest_language})
                  </span>
                  <p className="mt-1 whitespace-pre-wrap text-stone-700">{item.draft}</p>
                </div>
              )}

              <label className="mt-4 block">
                <span className="text-xs font-medium uppercase tracking-wide text-stone-500">
                  {changed
                    ? "Your edited reply"
                    : foreign
                      ? "The reply above, translated into Greek"
                      : "Draft reply"}
                </span>
                <textarea
                  rows={4}
                  value={text}
                  onChange={(e) => setEdits((m) => ({ ...m, [item.id]: e.target.value }))}
                  className="mt-1 w-full rounded-md border border-stone-300 px-3 py-2"
                />
              </label>

              <div className="mt-3 flex items-center gap-3">
                <button
                  onClick={() => decide(item, "approve")}
                  disabled={busy === item.id || empty}
                  className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                >
                  {changed ? "Send my version" : "Approve"}
                </button>
                <button
                  onClick={() => decide(item, "handoff")}
                  disabled={busy === item.id}
                  className="rounded-md border border-stone-300 px-4 py-2 text-sm font-medium disabled:opacity-50"
                >
                  I'll reply myself
                </button>
                {changed && (
                  <button
                    onClick={() =>
                      setEdits((m) => {
                        const next = { ...m };
                        delete next[item.id];
                        return next;
                      })
                    }
                    className="text-sm text-stone-500 underline"
                  >
                    Undo changes
                  </button>
                )}
              </div>

              {notes[item.id] && <p className="mt-3 text-sm text-red-700">{notes[item.id]}</p>}
            </article>
          );
        })}
      </div>
    </div>
  );
}
