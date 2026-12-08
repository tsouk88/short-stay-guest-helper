"use client";

import { useState } from "react";

// Stand-in for a real channel (WhatsApp later): a guest writes a message.
// Each submit gets a fresh external id, so a double click on the same submit
// is caught by the API's ON CONFLICT, while a new message is a new row.

const PROPERTIES = ["house-1", "house-2"];

// Same limit as Message.message in main.py (Field max_length). The API is the
// real check; this only stops the guest before they hit a 422.
const MAX_MESSAGE_CHARS = 1500;

export default function GuestForm() {
  const [name, setName] = useState("");
  const [property, setProperty] = useState(PROPERTIES[0]);
  const [message, setMessage] = useState("");
  const [externalId, setExternalId] = useState(() => crypto.randomUUID());
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [sending, setSending] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSending(true);
    setStatus(null);
    try {
      const res = await fetch("/api/message", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: externalId, name, property_id: property, message }),
      });
      if (!res.ok) {
        const text =
          res.status === 429
            ? "Too many messages for this property right now. Please try again later."
            : res.status === 422
              ? `The message could not be accepted. It must be at most ${MAX_MESSAGE_CHARS} characters.`
              : `The API answered ${res.status}.`;
        setStatus({ ok: false, text });
        return;
      }
      const data = await res.json();
      setStatus({ ok: true, text: `Received. Message id ${data.id}.` });
      setMessage("");
      setExternalId(crypto.randomUUID());
    } catch {
      setStatus({ ok: false, text: "Could not reach the API. Is uvicorn running?" });
    } finally {
      setSending(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold">Message the host</h1>
      <p className="mt-1 text-sm text-stone-500">
        Write in Greek, English or Turkish. The host replies after reviewing a draft.
      </p>

      <form onSubmit={submit} className="mt-8 space-y-5">
        <label className="block">
          <span className="text-sm font-medium">Your name</span>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 w-full rounded-md border border-stone-300 bg-white px-3 py-2"
          />
        </label>

        <label className="block">
          <span className="text-sm font-medium">Property</span>
          <select
            value={property}
            onChange={(e) => setProperty(e.target.value)}
            className="mt-1 w-full rounded-md border border-stone-300 bg-white px-3 py-2"
          >
            {PROPERTIES.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="text-sm font-medium">Message</span>
          <textarea
            required
            rows={5}
            maxLength={MAX_MESSAGE_CHARS}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            className="mt-1 w-full rounded-md border border-stone-300 bg-white px-3 py-2"
          />
          <span
            className={`mt-1 block text-right text-xs ${
              message.length >= MAX_MESSAGE_CHARS ? "text-red-700" : "text-stone-400"
            }`}
          >
            {message.length} / {MAX_MESSAGE_CHARS}
          </span>
        </label>

        <button
          type="submit"
          disabled={sending}
          className="rounded-md bg-stone-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {sending ? "Sending…" : "Send"}
        </button>
      </form>

      {status && (
        <p className={`mt-6 text-sm ${status.ok ? "text-emerald-700" : "text-red-700"}`}>
          {status.text}
        </p>
      )}
    </div>
  );
}
