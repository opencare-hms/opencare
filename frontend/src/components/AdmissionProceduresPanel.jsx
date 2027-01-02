// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import DataTable from "./DataTable.jsx";
import Modal from "./Modal.jsx";
import { Badge, Button, Card, ErrorAlert } from "./ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDate, todayIso } from "../lib/format.js";
import { useAsync, useDebounced } from "../lib/useList.js";

const CATEGORIES = [
  ["VISIT", "Visite"],
  ["DIAGNOSTIC", "Diagnostica"],
  ["LAB", "Laboratorio"],
  ["SURGERY", "Chirurgia"],
  ["THERAPY", "Terapie"],
  ["REHABILITATION", "Riabilitazione"],
  ["NURSING", "Infermieristica"],
  ["OTHER", "Altro"],
];

const CATEGORY_LABELS = Object.fromEntries(CATEGORIES);

function categoryLabel(value) {
  return CATEGORY_LABELS[value] ?? value;
}

function euro(value) {
  const number = Number(value ?? 0);
  if (Number.isNaN(number)) return "—";
  return `${number.toFixed(2).replace(".", ",")} €`;
}

export default function AdmissionProceduresPanel({ admissionId }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [selected, setSelected] = useState(null);
  const [performedOn, setPerformedOn] = useState(todayIso());
  const [quantity, setQuantity] = useState("1");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const debouncedQuery = useDebounced(query, 300);
  const records = useAsync(
    () => request(`/adt/admissions/${admissionId}/procedures`),
    [admissionId],
  );

  const catalogParams = new URLSearchParams({ limit: "25" });
  if (debouncedQuery.trim()) catalogParams.set("q", debouncedQuery.trim());
  if (category) catalogParams.set("category", category);
  const catalog = useAsync(
    () => request(`/adt/procedures/catalog?${catalogParams.toString()}`),
    [debouncedQuery, category, open],
  );

  const rows = records.data ?? [];
  const total = rows.reduce(
    (sum, row) => sum + Number(row.tariff ?? 0) * Number(row.quantity ?? 1),
    0,
  );

  function openDialog() {
    setSelected(null);
    setQuery("");
    setCategory("");
    setPerformedOn(todayIso());
    setQuantity("1");
    setNotes("");
    setError(null);
    setOpen(true);
  }

  async function submit() {
    if (!selected) return;
    setError(null);
    setBusy(true);
    try {
      await api.post(`/adt/admissions/${admissionId}/procedures`, {
        procedure_id: selected.id,
        performed_on: performedOn || undefined,
        quantity: Number(quantity) || 1,
        notes: notes.trim() || undefined,
      });
      setOpen(false);
      records.reload();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  async function remove(row) {
    setBusy(true);
    setError(null);
    try {
      await api.del(`/adt/admissions/${admissionId}/procedures/${row.id}`);
      records.reload();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Prestazioni erogate</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {rows.length} prestazioni · totale indicativo {euro(total)}
            </p>
          </div>
          <Button onClick={openDialog}>Aggiungi prestazione</Button>
        </div>
        {error ? <ErrorAlert error={error} className="m-3" /> : null}
        <DataTable
          loading={records.loading}
          error={records.error}
          columns={[
            { key: "performed_on", label: "Data", render: (row) => formatDate(row.performed_on) },
            { key: "code", label: "Codice" },
            { key: "name", label: "Prestazione", className: "max-w-md" },
            {
              key: "category",
              label: "Categoria",
              render: (row) => <Badge tone="teal">{categoryLabel(row.category)}</Badge>,
            },
            { key: "quantity", label: "Q.tà", align: "right" },
            { key: "tariff", label: "Tariffa", align: "right", render: (row) => euro(row.tariff) },
            {
              key: "notes",
              label: "Note",
              className: "max-w-xs whitespace-pre-wrap",
              render: (row) => row.notes || "—",
            },
            {
              key: "actions",
              label: "",
              render: (row) => (
                <Button
                  variant="ghost"
                  disabled={busy}
                  onClick={() => remove(row)}
                  className="text-rose-700"
                >
                  Rimuovi
                </Button>
              ),
            },
          ]}
          rows={rows}
          emptyTitle="Nessuna prestazione registrata"
          emptyDescription="Aggiungi le prestazioni erogate durante questo ricovero dal catalogo."
        />
      </Card>

      <Modal
        open={open}
        title="Aggiungi prestazione"
        description="Cerca una prestazione nel catalogo e registrala sul ricovero."
        onClose={() => setOpen(false)}
        size="xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)} disabled={busy}>
              Chiudi
            </Button>
            <Button onClick={submit} disabled={busy || !selected}>
              {busy ? "Registrazione…" : "Registra prestazione"}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          {error ? <ErrorAlert error={error} /> : null}

          <div className="flex flex-wrap gap-2">
            <input
              type="search"
              className="field-input min-w-[200px] flex-1"
              placeholder="Cerca per nome o codice (es. ecografia, PR-VIS)…"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
            <select
              className="field-input w-48"
              value={category}
              onChange={(event) => setCategory(event.target.value)}
            >
              <option value="">Tutte le categorie</option>
              {CATEGORIES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          <p className="text-xs text-slate-500">
            {catalog.loading
              ? "Ricerca in corso…"
              : `${catalog.data?.total ?? 0} prestazioni nel catalogo`}
          </p>
          {catalog.error ? <ErrorAlert error={catalog.error} /> : null}

          <div className="max-h-72 overflow-y-auto rounded-lg border border-slate-200">
            <table className="min-w-full text-xs">
              <thead className="sticky top-0 bg-slate-50">
                <tr className="border-b border-slate-200">
                  <th className="px-3 py-2 text-left font-semibold text-slate-500">Codice</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-500">Prestazione</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-500">Categoria</th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-500">Tariffa</th>
                  <th className="px-3 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(catalog.data?.items ?? []).map((item) => {
                  const isSelected = selected?.id === item.id;
                  return (
                    <tr key={item.id} className={isSelected ? "bg-teal-50" : ""}>
                      <td className="whitespace-nowrap px-3 py-1.5 text-slate-500">{item.code}</td>
                      <td className="px-3 py-1.5 text-slate-800">{item.name}</td>
                      <td className="whitespace-nowrap px-3 py-1.5 text-slate-500">
                        {categoryLabel(item.category)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-1.5 text-right tabular-nums text-slate-700">
                        {euro(item.tariff)}
                      </td>
                      <td className="px-3 py-1.5 text-right">
                        <Button
                          variant={isSelected ? "primary" : "secondary"}
                          onClick={() => setSelected(item)}
                        >
                          {isSelected ? "Selezionata" : "Seleziona"}
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {!catalog.loading && !(catalog.data?.items ?? []).length ? (
              <p className="px-3 py-6 text-center text-xs text-slate-500">
                Nessuna prestazione trovata.
              </p>
            ) : null}
          </div>

          {selected ? (
            <div className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-900">
              Prestazione scelta: <strong>{selected.name}</strong> ({selected.code})
            </div>
          ) : null}

          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="field-label" htmlFor="procedure-date">
                Data di esecuzione
              </label>
              <input
                id="procedure-date"
                type="date"
                className="field-input"
                value={performedOn}
                onChange={(event) => setPerformedOn(event.target.value)}
              />
            </div>
            <div>
              <label className="field-label" htmlFor="procedure-quantity">
                Quantità
              </label>
              <input
                id="procedure-quantity"
                type="number"
                min="1"
                max="999"
                className="field-input"
                value={quantity}
                onChange={(event) => setQuantity(event.target.value)}
              />
            </div>
            <div className="sm:col-span-3">
              <label className="field-label" htmlFor="procedure-notes">
                Note
              </label>
              <textarea
                id="procedure-notes"
                rows="2"
                className="field-input"
                placeholder="Facoltative: dettagli sulla prestazione erogata."
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
              />
            </div>
          </div>
          {busy ? null : (
            <p className="text-xs text-slate-500">
              {selected
                ? `Tariffa indicativa: ${euro(Number(selected.tariff) * (Number(quantity) || 1))}`
                : "Scegli una prestazione dall'elenco per registrarla."}
            </p>
          )}
        </div>
      </Modal>
    </>
  );
}

