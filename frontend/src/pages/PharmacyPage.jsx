// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDate, formatDateTime, humanize, todayIso } from "../lib/format.js";
import { useAsync, useList } from "../lib/useList.js";

const ITEM_KINDS = [
  ["DRUG", "Farmaco"],
  ["DEVICE", "Dispositivo"],
  ["SUPPLY", "Materiale di consumo"],
  ["REAGENT", "Reagente"],
];

const MOVEMENT_TYPES = [
  ["RECEIPT", "Carico"],
  ["ISSUE_DEPARTMENT", "Scarico a reparto"],
  ["ISSUE_PATIENT", "Scarico a paziente"],
  ["ISSUE_ER", "Scarico a pronto soccorso"],
  ["RETURN", "Reso"],
  ["DISPOSAL_EXPIRED", "Smaltimento scaduto"],
  ["ADJUSTMENT_INVENTORY", "Rettifica inventario"],
];

export default function PharmacyPage() {
  const [tab, setTab] = useState("items");
  const [itemOpen, setItemOpen] = useState(false);
  const [lotOpen, setLotOpen] = useState(false);
  const [thresholdOpen, setThresholdOpen] = useState(false);
  const [movementOpen, setMovementOpen] = useState(false);
  const [kitOpen, setKitOpen] = useState(false);
  const [checkKit, setCheckKit] = useState(null);
  const [start, setStart] = useState(todayIso());
  const [end, setEnd] = useState(todayIso());

  const items = useList("/pharmacy/items", { limit: 100, enabled: tab === "items" || tab === "lots" || tab === "thresholds" || tab === "movements" });
  const lots = useList("/pharmacy/lots", {
    limit: 100,
    enabled: tab === "lots" || movementOpen || thresholdOpen || kitOpen,
  });
  const thresholds = useList("/pharmacy/thresholds", { limit: 100, enabled: tab === "thresholds" });
  const movements = useList("/pharmacy/movements", { limit: 50, enabled: tab === "movements" });
  const kits = useList("/pharmacy/emergency-kits", { limit: 50, enabled: tab === "kits" });
  const consumption = useAsync(
    () => (tab === "consumption" ? request(`/pharmacy/reports/consumption?start=${start}&end=${end}`) : Promise.resolve(null)),
    [tab, start, end],
  );
  const alerts = useAsync(() => request("/pharmacy/alerts"), []);
  const departmentsState = useAsync(() => request("/reference/departments"), []);

  const itemOptions = items.items.map((item) => ({ value: item.id, label: `${item.code} · ${item.name}` }));
  const itemLabel = (id) => itemOptions.find((option) => option.value === id)?.label ?? id;
  const departmentOptions = (departmentsState.data ?? []).map((dept) => ({
    value: dept.id,
    label: dept.name,
  }));
  const lotOptions = lots.items.map((lot) => ({
    value: lot.id,
    label: `${lot.lot_number} · ${itemLabel(lot.item_id)} · ${lot.quantity ?? 0} disp.`,
  }));

  return (
    <div>
      <PageHeader
        title="Farmacia e magazzino"
        description="Catalogo farmaci, lotti e scadenze, soglie di riordino, kit di emergenza e consumi."
        actions={
          <>
            <Button variant="secondary" onClick={() => setMovementOpen(true)}>Movimento</Button>
            <Button onClick={() => setItemOpen(true)}>Nuovo articolo</Button>
          </>
        }
      />

      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Lotti in scadenza", alerts.data?.lots, "tone-warning"],
          ["Sotto soglia", alerts.data?.low_stock, "tone-danger"],
          ["Kit da verificare", alerts.data?.kits, "tone-warning"],
          ["Valore magazzino", alerts.data?.total_value_central ? `€ ${alerts.data.total_value_central}` : "—", "tone-default"],
        ].map(([label, value]) => (
          <Card key={label} className="p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
            <p className="mt-1 text-xl font-semibold text-slate-900">
              {Array.isArray(value) ? value.length : (value ?? "—")}
            </p>
          </Card>
        ))}
      </div>

      <Tabs
        tabs={[
          { id: "items", label: "Farmaci e materiali" },
          { id: "lots", label: "Lotti" },
          { id: "thresholds", label: "Soglie" },
          { id: "kits", label: "Kit emergenza" },
          { id: "movements", label: "Movimenti" },
          { id: "consumption", label: "Consumi" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "items" ? (
        <Card>
          <DataTable
            columns={[
              { key: "code", label: "Codice" },
              { key: "name", label: "Articolo" },
              { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
              { key: "unit", label: "Unità" },
              { key: "atc_code", label: "ATC" },
              { key: "controlled_drug", label: "Stupefacente", render: (row) => (row.controlled_drug ? <Badge tone="warning">Sì</Badge> : "—") },
              { key: "active", label: "Attivo", render: (row) => (row.active ? <Badge tone="success">Sì</Badge> : <Badge tone="neutral">No</Badge>) },
            ]}
            rows={items.items}
            loading={items.loading}
            error={items.error}
            emptyTitle="Catalogo vuoto"
          />
        </Card>
      ) : null}

      {tab === "lots" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Lotti</h2>
            <Button onClick={() => setLotOpen(true)}>Nuovo lotto</Button>
          </div>
          <DataTable
            columns={[
              { key: "lot_number", label: "Lotto" },
              { key: "item_id", label: "Articolo", render: (row) => items.items.find((item) => item.id === row.item_id)?.name ?? row.item_id },
              { key: "expiry_date", label: "Scadenza", render: (row) => formatDate(row.expiry_date) },
              { key: "quantity_received", label: "Quantità" },
              { key: "unit_cost", label: "Costo unitario" },
              { key: "status", label: "Stato", render: (row) => humanize(row.status) },
            ]}
            rows={lots.items}
            loading={lots.loading}
            error={lots.error}
            emptyTitle="Nessun lotto"
          />
        </Card>
      ) : null}

      {tab === "thresholds" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Soglie di riordino</h2>
            <Button onClick={() => setThresholdOpen(true)}>Nuova soglia</Button>
          </div>
          <DataTable
            columns={[
              { key: "item_id", label: "Articolo", render: (row) => items.items.find((item) => item.id === row.item_id)?.name ?? row.item_id },
              { key: "department_id", label: "Reparto", render: (row) => row.department_id ?? "Tutti" },
              { key: "min_quantity", label: "Minimo" },
              { key: "reorder_quantity", label: "Riordino" },
            ]}
            rows={thresholds.items}
            loading={thresholds.loading}
            error={thresholds.error}
            emptyTitle="Nessuna soglia"
          />
        </Card>
      ) : null}

      {tab === "kits" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Kit di emergenza</h2>
            <Button onClick={() => setKitOpen(true)}>Nuovo kit</Button>
          </div>
          <DataTable
            columns={[
              { key: "code", label: "Codice" },
              { key: "name", label: "Kit" },
              { key: "last_checked_at", label: "Ultimo controllo", render: (row) => (row.last_checked_at ? formatDateTime(row.last_checked_at) : "Mai") },
              { key: "complete", label: "Completezza", render: (row) => (row.complete === false ? <Badge tone="danger">Incompleto</Badge> : <Badge tone="success">Completo</Badge>) },
              {
                key: "check",
                label: "",
                align: "right",
                render: (row) => (
                  <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setCheckKit(row)}>
                    Verifica
                  </button>
                ),
              },
            ]}
            rows={kits.items}
            loading={kits.loading}
            error={kits.error}
            emptyTitle="Nessun kit"
          />
        </Card>
      ) : null}

      {tab === "movements" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Movimenti di magazzino</h2>
            <Button onClick={() => setMovementOpen(true)}>Registra movimento</Button>
          </div>
          <DataTable
            columns={[
              { key: "item_name", label: "Articolo", render: (row) => row.item_name ?? row.item_code ?? row.item_id },
              { key: "movement_type", label: "Tipo", render: (row) => humanize(row.movement_type) },
              { key: "signed_quantity", label: "Quantità", render: (row) => row.signed_quantity ?? row.quantity },
              { key: "reason", label: "Motivo" },
              { key: "occurred_at", label: "Quando", render: (row) => formatDateTime(row.occurred_at) },
            ]}
            rows={movements.items}
            loading={movements.loading}
            error={movements.error}
            emptyTitle="Nessun movimento"
          />
        </Card>
      ) : null}

      {tab === "consumption" ? (
        <Card className="p-5">
          <div className="flex flex-wrap items-end gap-3">
            <div><label className="field-label" htmlFor="start">Dal</label><input id="start" type="date" value={start} onChange={(e) => setStart(e.target.value)} className="field-input" /></div>
            <div><label className="field-label" htmlFor="end">Al</label><input id="end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} className="field-input" /></div>
            <Button variant="secondary" onClick={consumption.reload}>Calcola</Button>
          </div>
          {consumption.error ? <div className="mt-3"><ErrorAlert error={consumption.error} /></div> : null}
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50"><tr>{["Reparto", "Codice", "Articolo", "Unità", "Quantità"].map((h) => <th key={h} className="px-3 py-2 text-left text-[11px] uppercase tracking-wide text-slate-500">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-slate-100">
                {(consumption.data?.rows ?? consumption.data ?? []).map((row, index) => (
                  <tr key={index}>
                    <td className="px-3 py-2">{row.to_department_id ?? "—"}</td>
                    <td className="px-3 py-2 font-mono text-xs">{row.code}</td>
                    <td className="px-3 py-2">{row.name}</td>
                    <td className="px-3 py-2">{row.unit}</td>
                    <td className="px-3 py-2 font-medium">{row.quantity}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!(consumption.data?.rows ?? []).length ? <p className="py-6 text-center text-sm text-slate-500">Nessun consumo nel periodo.</p> : null}
          </div>
        </Card>
      ) : null}

      <ActionDialog
        open={itemOpen}
        title="Nuovo articolo di magazzino"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name", label: "Nome", required: true },
          { name: "kind", label: "Tipo", type: "select", options: ITEM_KINDS.map(([value, label]) => ({ value, label })) },
          { name: "unit", label: "Unità", placeholder: "flacone, confezione…" },
          { name: "atc_code", label: "Codice ATC" },
          { name: "controlled_drug", label: "Stupefacente", type: "checkbox", checkboxLabel: "Soggetto a registro stupefacenti" },
        ]}
        submitLabel="Crea articolo"
        onClose={() => setItemOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/pharmacy/items", payload);
          items.reload();
        }}
      />

      <ActionDialog
        open={lotOpen}
        title="Nuovo lotto"
        fields={[
          { name: "item_id", label: "Articolo", type: "select", required: true, options: itemOptions },
          { name: "lot_number", label: "Numero di lotto", required: true },
          { name: "expiry_date", label: "Scadenza", type: "date", required: true },
          { name: "quantity", label: "Quantità", type: "number", required: true },
          { name: "unit_cost", label: "Costo unitario", type: "number", step: "0.01" },
          { name: "reference_document", label: "Documento di riferimento" },
        ]}
        submitLabel="Registra lotto"
        onClose={() => setLotOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/pharmacy/lots", payload);
          lots.reload();
        }}
      />

      <ActionDialog
        open={thresholdOpen}
        title="Nuova soglia di riordino"
        fields={[
          { name: "item_id", label: "Articolo", type: "select", required: true, options: itemOptions },
          {
            name: "department_id",
            label: "Reparto",
            type: "select",
            options: departmentOptions,
            hint: "Vuoto = soglia globale",
          },
          { name: "min_quantity", label: "Quantità minima", type: "number", required: true },
          { name: "reorder_quantity", label: "Quantità di riordino", type: "number" },
        ]}
        submitLabel="Crea soglia"
        onClose={() => setThresholdOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/pharmacy/thresholds", payload);
          thresholds.reload();
        }}
      />

      <ActionDialog
        open={movementOpen}
        title="Movimento di magazzino"
        fields={[
          { name: "item_id", label: "Articolo", type: "select", required: true, options: itemOptions },
          { name: "movement_type", label: "Tipo", type: "select", required: true, options: MOVEMENT_TYPES.map(([value, label]) => ({ value, label })) },
          { name: "quantity", label: "Quantità", type: "number", required: true },
          {
            name: "lot_id",
            label: "Lotto",
            type: "select",
            options: lotOptions,
            hint: "Obbligatorio per gli scarichi.",
          },
          {
            name: "department_id",
            label: "Reparto",
            type: "select",
            options: departmentOptions,
          },
          { name: "reason", label: "Motivo", full: true },
        ]}
        submitLabel="Registra movimento"
        size="lg"
        onClose={() => setMovementOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/pharmacy/movements", payload);
          movements.reload();
        }}
      />

      <ActionDialog
        open={kitOpen}
        title="Nuovo kit di emergenza"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name", label: "Nome", required: true },
          {
            name: "department_id",
            label: "Reparto",
            type: "select",
            options: departmentOptions,
            hint: "Vuoto = kit trasversale",
          },
          {
            name: "items",
            label: "Contenuto",
            type: "multiselect",
            full: true,
            options: itemOptions,
            hint: "Ogni articolo selezionato entra nel kit con quantità 1, modificabile dopo.",
          },
        ]}
        submitLabel="Crea kit"
        size="lg"
        onClose={() => setKitOpen(false)}
        onSubmit={async (payload) => {
          const { items: selected, ...rest } = payload;
          await api.post("/pharmacy/emergency-kits", {
            ...rest,
            items: (selected ?? []).map((itemId) => ({
              item_id: itemId,
              required_quantity: 1,
            })),
          });
          kits.reload();
        }}
      />

      <ActionDialog
        open={Boolean(checkKit)}
        title={`Verifica kit ${checkKit?.code ?? ""}`}
        fields={[
          { name: "complete", label: "Kit completo", type: "checkbox", required: true, defaultValue: true, checkboxLabel: "Tutto presente e integro" },
          { name: "discrepancies", label: "Mancanze o anomalie", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra verifica"
        onClose={() => setCheckKit(null)}
        onSubmit={async (payload) => {
          await api.post(`/pharmacy/emergency-kits/${checkKit.id}/checks`, payload);
          kits.reload();
        }}
      />
    </div>
  );
}
