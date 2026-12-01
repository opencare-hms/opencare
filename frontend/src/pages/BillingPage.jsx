// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { downloadFile } from "../lib/download.js";
import { formatDate, formatDateTime, formatNumber, humanize } from "../lib/format.js";
import { useAsync, useList } from "../lib/useList.js";

function ChargeDetail({ chargeId, onClose, onChanged }) {
  const [itemOpen, setItemOpen] = useState(false);
  const [paymentOpen, setPaymentOpen] = useState(false);
  const [invoiceOpen, setInvoiceOpen] = useState(false);

  const { data, loading, error, reload } = useAsync(
    () => request(`/billing/charges/${chargeId}`),
    [chargeId],
  );
  const priceLists = useList("/billing/price-lists", { limit: 50 });
  const [priceListId, setPriceListId] = useState("");
  const priceItems = useList(`/billing/price-lists/${priceListId}/items`, {
    limit: 100,
    enabled: Boolean(priceListId),
  });

  const charge = data?.charge ?? {};
  const items = data?.items ?? [];
  const payments = data?.payments ?? [];
  const invoice = data?.invoice?.[0] ?? data?.invoice ?? null;

  async function run(path, body) {
    await api.post(path, body);
    reload();
    onChanged?.();
  }

  return (
    <Modal
      open
      size="xl"
      title={`Addebito ${charge.number ?? chargeId}`}
      description={data?.patient ? `${data.patient.full_name ?? data.patient.last_name ?? ""} · ${humanize(charge.status ?? "")}` : undefined}
      onClose={onClose}
      footer={
        <div className="flex w-full flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setItemOpen(true)}>Aggiungi voce</Button>
          <Button variant="secondary" onClick={() => setPaymentOpen(true)}>Registra pagamento</Button>
          <Button variant="secondary" onClick={() => setInvoiceOpen(true)}>Emetti fattura</Button>
          {invoice ? (
            <Button variant="secondary" onClick={() => downloadFile(`/billing/invoices/${invoice.id}/pdf`, "fattura.pdf")}>
              PDF fattura
            </Button>
          ) : null}
          {payments[0] ? (
            <Button variant="ghost" onClick={() => downloadFile(`/billing/receipts/${payments[0].id}/pdf`, "ricevuta.pdf")}>
              Ricevuta
            </Button>
          ) : null}
          {charge.status !== "CLOSED" ? (
            <Button onClick={async () => { await run(`/billing/charges/${chargeId}/close`, {}); }}>Chiudi addebito</Button>
          ) : null}
        </div>
      }
    >
      {loading ? <LoadingBlock /> : error ? <ErrorAlert error={error} /> : (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div><p className="text-[11px] uppercase text-slate-500">Totale</p><p className="text-lg font-semibold">€ {formatNumber(charge.total ?? charge.amount ?? 0)}</p></div>
            <div><p className="text-[11px] uppercase text-slate-500">Stato</p><p>{humanize(charge.status ?? "—")}</p></div>
            <div><p className="text-[11px] uppercase text-slate-500">Pagato</p><p>€ {formatNumber(payments.reduce((sum, payment) => sum + Number(payment.amount ?? 0), 0))}</p></div>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-slate-900">Voci</h3>
            <DataTable
              dense
              columns={[
                { key: "description", label: "Descrizione", render: (row) => row.description ?? row.description_key ?? "—" },
                { key: "quantity", label: "Q.tà" },
                { key: "unit_amount", label: "Prezzo", render: (row) => `€ ${formatNumber(row.unit_amount)}` },
                { key: "amount", label: "Totale", render: (row) => `€ ${formatNumber(row.amount ?? Number(row.unit_amount ?? 0) * Number(row.quantity ?? 1))}` },
              ]}
              rows={items}
              emptyTitle="Nessuna voce"
            />
          </div>

          <div>
            <h3 className="text-sm font-semibold text-slate-900">Pagamenti</h3>
            <DataTable
              dense
              columns={[
                { key: "method", label: "Metodo", render: (row) => humanize(row.method) },
                { key: "amount", label: "Importo", render: (row) => `€ ${formatNumber(row.amount)}` },
                { key: "paid_at", label: "Data", render: (row) => formatDateTime(row.paid_at ?? row.created_at) },
              ]}
              rows={payments}
              emptyTitle="Nessun pagamento"
            />
          </div>

          <ActionDialog
            open={itemOpen}
            title="Aggiungi voce all'addebito"
            fields={[
              { name: "price_list_id", label: "Listino", type: "select", options: priceLists.items.map((list) => ({ value: list.id, label: `${list.code} · ${list.name}` })) },
              { name: "price_item_id", label: "Voce di listino (ID)", hint: "Oppure descrizione e importo liberi." },
              { name: "description", label: "Descrizione libera", full: true },
              { name: "quantity", label: "Quantità", type: "number", defaultValue: 1 },
              { name: "unit_amount", label: "Importo unitario", type: "number", step: "0.01" },
            ]}
            submitLabel="Aggiungi voce"
            onClose={() => setItemOpen(false)}
            onSubmit={async (payload) => { await run(`/billing/charges/${chargeId}/items`, payload); }}
          >
            <div className="mb-3 flex gap-2">
              <select value={priceListId} onChange={(e) => setPriceListId(e.target.value)} className="field-input">
                <option value="">Scegli un listino per vedere le voci</option>
                {priceLists.items.map((list) => <option key={list.id} value={list.id}>{list.code} · {list.name}</option>)}
              </select>
            </div>
            {priceItems.items.length ? (
              <ul className="mb-2 max-h-40 overflow-y-auto rounded border border-slate-200 text-xs">
                {priceItems.items.map((item) => (
                  <li key={item.id} className="flex justify-between border-b border-slate-100 px-2 py-1 last:border-b-0">
                    <span>{item.code} · {item.description_key}</span>
                    <span>€ {formatNumber(item.amount)}</span>
                  </li>
                ))}
              </ul>
            ) : null}
          </ActionDialog>

          <ActionDialog
            open={paymentOpen}
            title="Registra pagamento"
            fields={[
              { name: "method", label: "Metodo", type: "select", required: true, options: ["CASH", "CARD", "BANK", "INSURANCE", "EXEMPT"].map((value) => ({ value, label: humanize(value) })) },
              { name: "amount", label: "Importo", type: "number", required: true, step: "0.01" },
              { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
            ]}
            submitLabel="Registra pagamento"
            onClose={() => setPaymentOpen(false)}
            onSubmit={async (payload) => { await run(`/billing/charges/${chargeId}/payments`, payload); }}
          />

          <ActionDialog
            open={invoiceOpen}
            title="Emetti fattura"
            fields={[
              { name: "amount", label: "Importo", type: "number", step: "0.01" },
              { name: "fiscal_data", label: "Dati fiscali (JSON)", type: "json", required: true, rows: 4, full: true, placeholder: '{ "ragione_sociale": "…", "partita_iva": "…" }' },
            ]}
            submitLabel="Emetti fattura"
            onClose={() => setInvoiceOpen(false)}
            onSubmit={async (payload) => { await run("/billing/invoices", { ...payload, charge_id: chargeId }); }}
          />
        </div>
      )}
    </Modal>
  );
}

export default function BillingPage() {
  const [tab, setTab] = useState("charges");
  const [chargeOpen, setChargeOpen] = useState(false);
  const [patient, setPatient] = useState(null);
  const [chargeId, setChargeId] = useState("");
  const [openCharge, setOpenCharge] = useState(null);
  const [priceListOpen, setPriceListOpen] = useState(false);
  const [priceItemFor, setPriceItemFor] = useState(null);
  const [sessionOpen, setSessionOpen] = useState(false);
  const [closeSession, setCloseSession] = useState(null);
  const [exemptionOpen, setExemptionOpen] = useState(false);
  const [agreementOpen, setAgreementOpen] = useState(false);

  const priceLists = useList("/billing/price-lists", { limit: 50 });
  const sessions = useList("/billing/cash-sessions", { limit: 30, enabled: tab === "cash" });
  const exemptions = useList("/exemptions", { limit: 100, enabled: tab === "catalog" });
  const agreements = useList("/insurance-agreements", { limit: 50, enabled: tab === "catalog" });

  return (
    <div>
      <PageHeader
        title="Fatturazione e cassa"
        description="Addebiti, pagamenti, fatture, listini e chiusura di cassa."
        actions={<Button onClick={() => setChargeOpen(true)}>Nuovo addebito</Button>}
      />

      <Tabs
        tabs={[
          { id: "charges", label: "Addebiti" },
          { id: "price", label: "Listini" },
          { id: "cash", label: "Cassa" },
          { id: "catalog", label: "Esenzioni e convenzioni" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "charges" ? (
        <Card className="p-5">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex-1">
              <label className="field-label" htmlFor="charge-id">Apri addebito per ID</label>
              <input id="charge-id" value={chargeId} onChange={(event) => setChargeId(event.target.value)} className="field-input" placeholder="ID dell'addebito" />
            </div>
            <Button variant="secondary" onClick={() => setOpenCharge(chargeId.trim())} disabled={!chargeId.trim()}>Apri</Button>
            <Button onClick={() => setChargeOpen(true)}>Crea addebito</Button>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Il backend non espone un elenco globale degli addebiti: si aprono per ID o si creano
            dal paziente. Dalla cartella paziente è possibile creare un addebito e tornare qui.
          </p>
        </Card>
      ) : null}

      {tab === "price" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Listini prezzi</h2>
            <Button onClick={() => setPriceListOpen(true)}>Nuovo listino</Button>
          </div>
          <DataTable
            columns={[
              { key: "code", label: "Codice" },
              { key: "name", label: "Nome" },
              { key: "valid_from", label: "Dal", render: (row) => formatDate(row.valid_from) },
              { key: "valid_to", label: "Al", render: (row) => formatDate(row.valid_to) },
              { key: "active", label: "Attivo", render: (row) => (row.active ? <Badge tone="success">Sì</Badge> : <Badge tone="neutral">No</Badge>) },
              {
                key: "items",
                label: "",
                align: "right",
                render: (row) => (
                  <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setPriceItemFor(row)}>
                    Voci
                  </button>
                ),
              },
            ]}
            rows={priceLists.items}
            loading={priceLists.loading}
            error={priceLists.error}
            emptyTitle="Nessun listino"
          />
        </Card>
      ) : null}

      {tab === "cash" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Sessioni di cassa</h2>
            <Button onClick={() => setSessionOpen(true)}>Apri cassa</Button>
          </div>
          <DataTable
            columns={[
              { key: "opened_at", label: "Aperta", render: (row) => formatDateTime(row.opened_at) },
              { key: "closed_at", label: "Chiusa", render: (row) => (row.closed_at ? formatDateTime(row.closed_at) : "—") },
              { key: "opening_float", label: "Fondo iniziale", render: (row) => `€ ${formatNumber(row.opening_float)}` },
              { key: "expected_total", label: "Atteso", render: (row) => `€ ${formatNumber(row.expected_total)}` },
              { key: "counted_total", label: "Contato", render: (row) => (row.counted_total !== null && row.counted_total !== undefined ? `€ ${formatNumber(row.counted_total)}` : "—") },
              { key: "difference", label: "Differenza", render: (row) => (row.difference !== null && row.difference !== undefined ? <span className={Number(row.difference) !== 0 ? "font-semibold text-rose-700" : ""}>€ {formatNumber(row.difference)}</span> : "—") },
              { key: "status", label: "Stato", render: (row) => (row.status === "OPEN" ? <Badge tone="warning">Aperta</Badge> : <Badge tone="neutral">Chiusa</Badge>) },
              {
                key: "close",
                label: "",
                align: "right",
                render: (row) => (row.status === "OPEN" ? <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setCloseSession(row)}>Chiudi</button> : null),
              },
            ]}
            rows={sessions.items}
            loading={sessions.loading}
            error={sessions.error}
            emptyTitle="Nessuna sessione di cassa"
          />
        </Card>
      ) : null}

      {tab === "catalog" ? (
        <div className="grid gap-4 xl:grid-cols-2">
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Esenzioni</h2>
              <Button onClick={() => setExemptionOpen(true)}>Nuova esenzione</Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "code", label: "Codice" },
                { key: "description_key", label: "Descrizione" },
                { key: "active", label: "Attiva", render: (row) => (row.active ? "Sì" : "No") },
              ]}
              rows={exemptions.items}
              emptyTitle="Nessuna esenzione"
            />
          </Card>
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Convenzioni assicurative</h2>
              <Button onClick={() => setAgreementOpen(true)}>Nuova convenzione</Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "code", label: "Codice" },
                { key: "name", label: "Nome" },
                { key: "discount_percent", label: "Sconto %" },
                { key: "active", label: "Attiva", render: (row) => (row.active ? "Sì" : "No") },
              ]}
              rows={agreements.items}
              emptyTitle="Nessuna convenzione"
            />
          </Card>
        </div>
      ) : null}

      <ActionDialog
        open={chargeOpen}
        title="Nuovo addebito"
        fields={[
          { name: "price_list_id", label: "Listino", type: "select", options: priceLists.items.map((list) => ({ value: list.id, label: `${list.code} · ${list.name}` })) },
          { name: "insurance_agreement_id", label: "Convenzione (ID)" },
        ]}
        submitLabel="Crea addebito"
        onClose={() => { setChargeOpen(false); setPatient(null); }}
        onSubmit={async (payload) => {
          if (!patient) throw new Error("Selezionare il paziente.");
          const created = await api.post("/billing/charges", { ...payload, patient_id: patient.id });
          setChargeOpen(false);
          setPatient(null);
          setOpenCharge(created.charge?.id ?? created.id);
        }}
      >
        <PatientSearchInput selected={patient} onSelect={setPatient} />
      </ActionDialog>

      <ActionDialog
        open={priceListOpen}
        title="Nuovo listino"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name", label: "Nome", required: true },
          { name: "valid_from", label: "Valido dal", type: "date" },
          { name: "valid_to", label: "Valido al", type: "date" },
          { name: "active", label: "Attivo", type: "checkbox", defaultValue: true, checkboxLabel: "Listino attivo" },
        ]}
        submitLabel="Crea listino"
        onClose={() => setPriceListOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/billing/price-lists", payload);
          priceLists.reload();
        }}
      />

      <ActionDialog
        open={Boolean(priceItemFor)}
        title={`Nuova voce · ${priceItemFor?.code ?? ""}`}
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "description_key", label: "Descrizione" },
          { name: "amount", label: "Importo", type: "number", required: true, step: "0.01" },
          { name: "kind", label: "Tipo", placeholder: "SERVICE, DRUG, EXAM…" },
          { name: "ticket_applicable", label: "Ticket", type: "checkbox", checkboxLabel: "Soggetta a ticket" },
        ]}
        submitLabel="Aggiungi voce"
        onClose={() => setPriceItemFor(null)}
        onSubmit={async (payload) => {
          await api.post(`/billing/price-lists/${priceItemFor.id}/items`, payload);
          setPriceItemFor(null);
        }}
      />

      <ActionDialog
        open={sessionOpen}
        title="Apri sessione di cassa"
        fields={[{ name: "opening_float", label: "Fondo cassa iniziale", type: "number", step: "0.01", defaultValue: 0 }]}
        submitLabel="Apri cassa"
        onClose={() => setSessionOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/billing/cash-sessions", payload);
          sessions.reload();
        }}
      />

      <ActionDialog
        open={Boolean(closeSession)}
        title="Chiusura di cassa"
        fields={[
          { name: "counted_total", label: "Totale contato", type: "number", required: true, step: "0.01" },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Chiudi cassa"
        onClose={() => setCloseSession(null)}
        onSubmit={async (payload) => {
          await api.post(`/billing/cash-sessions/${closeSession.id}/close`, payload);
          sessions.reload();
        }}
      />

      <ActionDialog
        open={exemptionOpen}
        title="Nuova esenzione"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "description_key", label: "Descrizione" },
          { name: "active", label: "Attiva", type: "checkbox", defaultValue: true, checkboxLabel: "Esenzione attiva" },
        ]}
        submitLabel="Crea esenzione"
        onClose={() => setExemptionOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/exemptions", payload);
          exemptions.reload();
        }}
      />

      <ActionDialog
        open={agreementOpen}
        title="Nuova convenzione"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name", label: "Nome", required: true },
          { name: "discount_percent", label: "Sconto %", type: "number", step: "0.01" },
          { name: "valid_from", label: "Valida dal", type: "date" },
          { name: "valid_to", label: "Valida al", type: "date" },
          { name: "active", label: "Attiva", type: "checkbox", defaultValue: true, checkboxLabel: "Convenzione attiva" },
        ]}
        submitLabel="Crea convenzione"
        onClose={() => setAgreementOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/insurance-agreements", payload);
          agreements.reload();
        }}
      />

      {openCharge ? (
        <ChargeDetail chargeId={openCharge} onClose={() => setOpenCharge(null)} />
      ) : null}
    </div>
  );
}
