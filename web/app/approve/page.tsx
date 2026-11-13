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
};

const POLL_MS = 5000;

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

  async function decide(item: Pending, choice: "approve" | "reject") {
    const text = edits[item.id];
    const edited = choice === "approve" && text !== undefined && text !== (item.draft ?? "");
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
        Approve the draft as it is, change the text and send your version, or reject it.
      </p>

      {loadError && <p className="mt-6 text-sm text-red-700">{loadError}</p>}

      {!loadError && items.length === 0 && (
        <p className="mt-10 text-stone-500">Nothing waiting. New drafts appear here on their own.</p>
      )}

      <div className="mt-8 space-y-6">
        {items.map((item) => {
          const text = edits[item.id] ?? item.draft ?? "";
          const changed = edits[item.id] !== undefined && edits[item.id] !== (item.draft ?? "");
          const empty = text.trim() === "";
          return (
            <article key={item.id} className="rounded-lg border border-stone-200 bg-white p-5">
              <header className="flex flex-wrap gap-x-3 text-sm text-stone-500">
                <span className="font-medium text-stone-800">{item.sender_ref}</span>
                <span>{item.property_id}</span>
                <span>{new Date(item.created_at).toLocaleString()}</span>
              </header>

              <p className="mt-3 whitespace-pre-wrap">{item.body}</p>

              <label className="mt-4 block">
                <span className="text-xs font-medium uppercase tracking-wide text-stone-500">
                  {changed ? "Your edited reply" : "Draft reply"}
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
                  onClick={() => decide(item, "reject")}
                  disabled={busy === item.id}
                  className="rounded-md border border-stone-300 px-4 py-2 text-sm font-medium disabled:opacity-50"
                >
                  Reject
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
