// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useRef, useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";

function ChatPanel() {
  const [body, setBody] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const chat = useAsync(() => request("/collab/chat?limit=80"), []);
  const listRef = useRef(null);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [chat.data]);

  async function send(event) {
    event.preventDefault();
    if (!body.trim()) return;
    setError(null);
    setBusy(true);
    try {
      await api.post("/collab/chat", { body: body.trim() });
      setBody("");
      chat.reload();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="flex h-[520px] flex-col">
      <div className="border-b border-slate-100 px-4 py-3">
        <h2 className="text-sm font-semibold text-slate-900">Chat interna</h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Messaggi visibili a tutti gli utenti della struttura.
        </p>
      </div>
      <div ref={listRef} className="flex-1 space-y-2 overflow-y-auto px-4 py-3">
        {chat.loading ? <LoadingBlock /> : null}
        {chat.error ? <ErrorAlert error={chat.error} /> : null}
        {(chat.data ?? []).map((message) => (
          <div key={message.id} className="rounded-lg bg-slate-50 px-3 py-2">
            <div className="flex items-center justify-between gap-2 text-[11px] text-slate-500">
              <span className="font-semibold text-slate-700">{message.author_name ?? "Utente"}</span>
              <span>{formatDateTime(message.created_at)}</span>
            </div>
            <p className="mt-1 whitespace-pre-wrap text-[13px] text-slate-800">{message.body}</p>
          </div>
        ))}
        {!chat.loading && !(chat.data ?? []).length ? (
          <p className="py-8 text-center text-xs text-slate-500">Nessun messaggio.</p>
        ) : null}
      </div>
      {error ? <ErrorAlert error={error} className="mx-4 mb-2" /> : null}
      <form onSubmit={send} className="flex gap-2 border-t border-slate-100 px-4 py-3">
        <input
          className="field-input flex-1"
          placeholder="Scrivi un messaggio…"
          value={body}
          onChange={(event) => setBody(event.target.value)}
          maxLength={4000}
        />
        <Button type="submit" disabled={busy || !body.trim()}>
          {busy ? "Invio…" : "Invia"}
        </Button>
      </form>
    </Card>
  );
}

function BulletinPanel() {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState(null);
  const bulletin = useAsync(() => request("/collab/bulletin?limit=80"), []);

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Bacheca</h2>
            <p className="mt-0.5 text-xs text-slate-500">Avvisi e comunicazioni per il personale.</p>
          </div>
          <Button onClick={() => setOpen(true)}>Nuovo avviso</Button>
        </div>
        {error ? <ErrorAlert error={error} className="m-3" /> : null}
        {bulletin.error ? <ErrorAlert error={bulletin.error} className="m-3" /> : null}
        <ul className="divide-y divide-slate-100">
          {(bulletin.data ?? []).map((post) => (
            <li key={post.id} className="px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">{post.title}</h3>
                  {post.pinned ? <Badge tone="warning">In evidenza</Badge> : null}
                </div>
                <div className="flex items-center gap-2 text-[11px] text-slate-500">
                  <span>{post.author_name ?? "Utente"}</span>
                  <span>{formatDateTime(post.created_at)}</span>
                  <Button
                    variant="ghost"
                    className="text-rose-700"
                    onClick={async () => {
                      setError(null);
                      try {
                        await api.del(`/collab/bulletin/${post.id}`);
                        bulletin.reload();
                      } catch (caught) {
                        setError(caught);
                      }
                    }}
                  >
                    Elimina
                  </Button>
                </div>
              </div>
              <p className="mt-1 whitespace-pre-wrap text-[13px] text-slate-700">{post.body}</p>
            </li>
          ))}
          {!bulletin.loading && !(bulletin.data ?? []).length ? (
            <li className="px-4 py-8 text-center text-xs text-slate-500">Nessun avviso.</li>
          ) : null}
        </ul>
      </Card>

      <ActionDialog
        open={open}
        title="Nuovo avviso in bacheca"
        fields={[
          { name: "title", label: "Titolo", required: true, full: true },
          { name: "body", label: "Testo", type: "textarea", required: true, rows: 4, full: true },
          { name: "pinned", label: "In evidenza", type: "checkbox", checkboxLabel: "Metti in evidenza" },
        ]}
        submitLabel="Pubblica"
        onClose={() => setOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/collab/bulletin", payload);
          bulletin.reload();
        }}
      />
    </>
  );
}

export default function CollabPage() {
  const [tab, setTab] = useState("chat");
  return (
    <div>
      <PageHeader
        title="Comunicazioni"
        description="Funzioni social per il personale: chat interna, bacheca e consegne di turno."
      />
      <Tabs
        tabs={[
          { id: "chat", label: "Chat" },
          { id: "bulletin", label: "Bacheca" },
        ]}
        value={tab}
        onChange={setTab}
      />
      {tab === "chat" ? <ChatPanel /> : null}
      {tab === "bulletin" ? <BulletinPanel /> : null}
      <p className="mt-4 text-xs text-slate-500">
        Le consegne del giorno si trovano nella scheda «Consegne turno» di ogni ricovero.
      </p>
    </div>
  );
}
