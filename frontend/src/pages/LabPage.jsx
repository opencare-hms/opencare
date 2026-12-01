// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Alert, Badge, Button, Card, ErrorAlert } from "../components/ui.jsx";
import { api, describeError, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { LAB_STATUS } from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";
import { useDebounced } from "../lib/useList.js";

function requestFields({ accesses, admissions, tests }) {
  return [
    { name: "kind", label: "Tipo", type: "select", defaultValue: "LAB", options: [{ value: "LAB", label: "Laboratorio" }, { value: "IMAGING", label: "Imaging" }, { value: "CONSULTATION", label: "Consulenza" }, { value: "PROCEDURE", label: "Procedura" }] },
    { name: "priority", label: "Priorità", type: "select", defaultValue: "ROUTINE", options: [{ value: "ROUTINE", label: "Routine" }, { value: "URGENT", label: "Urgente" }, { value: "STAT", label: "STAT" }] },
    {
      name: "er_access_id",
      label: "Accesso in pronto soccorso",
      type: "select",
      options: accesses.map((access) => ({
        value: access.id,
        label: `${access.access_number} · ${access.patient_name}`,
      })),
    },
    {
      name: "encounter_id",
      label: "Ricovero",
      type: "select",
      options: admissions.map((admission) => ({
        value: admission.encounter_id,
        label: `${admission.chart_number} · ${admission.patient_name} · ${admission.department_name ?? "—"}`,
      })),
    },
    { name: "clinical_question", label: "Quesito clinico", type: "textarea", rows: 2, full: true },
    {
      name: "lab_test_ids",
      label: "Esami richiesti",
      type: "multiselect",
      full: true,
      options: tests.map((test) => ({
        value: test.id,
        label: `${test.code}${test.name_key ? ` · ${test.name_key}` : ""}`,
      })),
      hint: "Selezionare uno o più esami (Ctrl/Cmd per la selezione multipla).",
    },
  ];
}

/** Refertazione: un campo per ogni esame richiesto, niente JSON da comporre. */
function ResultsDialog({ requestId, onClose, onSaved }) {
  const [detail, setDetail] = useState(null);
  const [values, setValues] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!requestId) return;
    let cancelled = false;
    setDetail(null);
    setValues({});
    setError(null);
    request(`/lab/requests/${requestId}`)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch((caught) => {
        if (!cancelled) setError(caught);
      });
    return () => {
      cancelled = true;
    };
  }, [requestId]);

  async function submit(event) {
    event.preventDefault();
    const results = (detail?.items ?? []).flatMap((item) => {
      const raw = String(values[item.item_id] ?? "").trim();
      if (!raw) return [];
      if (item.result_type === "NUMERIC") {
        const parsed = Number(raw.replace(",", "."));
        if (Number.isNaN(parsed)) return [];
        return [{ item_id: item.item_id, value_numeric: parsed }];
      }
      return [{ item_id: item.item_id, value_text: raw }];
    });
    if (!results.length) {
      setError(new Error("Inserire almeno un risultato."));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.post(`/lab/requests/${requestId}/results`, { results });
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(requestId)}
      title="Inserimento risultati"
      description="Un valore per ogni esame richiesto; le righe lasciate vuote non vengono inviate."
      size="lg"
      onClose={busy ? () => {} : onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="lab-results" disabled={busy}>
            {busy ? "Salvataggio…" : "Salva risultati"}
          </Button>
        </>
      }
    >
      <form id="lab-results" onSubmit={submit} className="space-y-3">
        {!detail && !error ? (
          <p className="text-sm text-slate-500">Caricamento esami…</p>
        ) : null}
        {(detail?.items ?? []).map((item) => (
          <div key={item.item_id} className="grid grid-cols-[1fr_130px_110px] items-center gap-2">
            <span className="text-sm text-slate-700">
              {item.test_code}
              {item.name_key ? ` · ${item.name_key}` : ""}
            </span>
            <input
              id={`res-${item.item_id}`}
              className="field-input"
              value={values[item.item_id] ?? ""}
              onChange={(event) =>
                setValues((previous) => ({
                  ...previous,
                  [item.item_id]: event.target.value,
                }))
              }
              inputMode={item.result_type === "NUMERIC" ? "decimal" : "text"}
              placeholder={item.result_type === "NUMERIC" ? "valore" : "esito"}
            />
            <span className="text-xs text-slate-500">
              {item.result_type === "NUMERIC" ? (item.unit ?? "") : item.result_type}
            </span>
          </div>
        ))}
        {detail && !(detail.items ?? []).length ? (
          <p className="text-sm text-slate-500">Nessun esame associato alla richiesta.</p>
        ) : null}
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}

export default function LabPage() {
  const [tab, setTab] = useState("requests");
  const [statusFilter, setStatusFilter] = useState("");
  const [requestOpen, setRequestOpen] = useState(false);
  const [testOpen, setTestOpen] = useState(false);
  const [rangeFor, setRangeFor] = useState(null);
  const [resultsFor, setResultsFor] = useState(null);
  const [patientQuery, setPatientQuery] = useState("");
  const [requestOptions, setRequestOptions] = useState({
    accesses: [],
    admissions: [],
    tests: [],
  });
  const debouncedQuery = useDebounced(patientQuery, 300);

  useEffect(() => {
    if (!requestOpen) return;
    let cancelled = false;
    Promise.all([
      request("/er/accesses?open=true&limit=100"),
      request("/adt/admissions?active_only=true&limit=100"),
      request("/lab/tests?limit=200"),
    ])
      .then(([accesses, admissions, catalog]) => {
        if (cancelled) return;
        const list = (value) => (Array.isArray(value) ? value : (value?.items ?? []));
        setRequestOptions({
          accesses: list(accesses),
          admissions: list(admissions),
          tests: list(catalog),
        });
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [requestOpen]);

  const requests = useList("/lab/requests", {
    params: { status: statusFilter },
    limit: 40,
    enabled: tab === "requests",
  });
  const tests = useList("/lab/tests", { limit: 100, enabled: tab === "tests" });
  const ranges = useList(`/lab/tests/${rangeFor?.id}/ranges`, {
    limit: 50,
    enabled: Boolean(rangeFor),
  });

  const series = useAsync(
    () =>
      debouncedQuery.trim()
        ? request(`/lab/results/series?patient_id=${encodeURIComponent(debouncedQuery.trim())}&test_code=`)
        : Promise.resolve([]),
    [debouncedQuery],
  );

  async function action(path, body) {
    await api.post(path, body);
    requests.reload();
  }

  return (
    <div>
      <PageHeader
        title="Laboratorio e diagnostica"
        description="Richieste, accettazione, raccolta, refertazione e validazione degli esami."
        actions={
          <>
            <Button variant="secondary" onClick={() => setTestOpen(true)}>Nuovo esame</Button>
            <Button onClick={() => setRequestOpen(true)}>Nuova richiesta</Button>
          </>
        }
      />

      <Tabs
        tabs={[
          { id: "requests", label: "Richieste" },
          { id: "tests", label: "Catalogo esami" },
          { id: "series", label: "Serie storiche" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "requests" ? (
        <Card>
          <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="field-input w-auto">
              <option value="">Tutti gli stati</option>
              {Object.entries(LAB_STATUS).map(([value, info]) => (
                <option key={value} value={value}>{info.label}</option>
              ))}
            </select>
            <Badge tone="neutral">{requests.items.length} richieste</Badge>
          </div>
          <div className="divide-y divide-slate-100">
            {requests.items.map((row) => {
              const requestData = row.request ?? row;
              const patient = row.patient ?? {
                last_name: row.last_name,
                first_name: row.first_name,
              };
              const itemNames = (row.items ?? [])
                .map((item) => item.name ?? item.code)
                .join(", ");
              const status = requestData.status;
              return (
                <div key={requestData.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <div className="min-w-[200px] flex-1">
                    <p className="text-sm font-medium text-slate-900">
                      {(patient.full_name ?? `${patient.last_name ?? ""} ${patient.first_name ?? ""}`.trim()) || "Paziente"}
                    </p>
                    <p className="text-xs text-slate-500">
                      {requestData.kind ?? "LAB"} · {requestData.priority ?? "ROUTINE"} ·{" "}
                      {requestData.requested_at ? formatDateTime(requestData.requested_at) : "—"}
                    </p>
                    <p className="text-xs text-slate-500">
                      {itemNames ||
                        (row.items_count ? `${row.items_count} esami richiesti` : "") ||
                        requestData.clinical_question ||
                        "—"}
                    </p>
                  </div>
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${LAB_STATUS[status]?.tone ?? "bg-slate-100 text-slate-600"}`}>
                    {LAB_STATUS[status]?.label ?? humanize(status)}
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {status === "REQUESTED" ? (
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => action(`/lab/requests/${requestData.id}/accept`)}>Accetta</button>
                    ) : null}
                    {status === "ACCEPTED" ? (
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => action(`/lab/requests/${requestData.id}/collect`, {})}>Raccogli</button>
                    ) : null}
                    {["COLLECTED", "IN_PROGRESS"].includes(status) ? (
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setResultsFor(requestData)}>Inserisci risultati</button>
                    ) : null}
                    {status === "RESULTED" ? (
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => action(`/lab/requests/${requestData.id}/validate`)}>Valida</button>
                    ) : null}
                    {!["VALIDATED", "DELIVERED", "CANCELLED"].includes(status) ? (
                      <button
                        type="button"
                        className="text-xs font-semibold text-rose-700 hover:underline"
                        onClick={async () => {
                          const reason = window.prompt("Motivo dell'annullamento:");
                          if (!reason) return;
                          await action(`/lab/requests/${requestData.id}/cancel`, { reason });
                        }}
                      >
                        Annulla
                      </button>
                    ) : null}
                  </div>
                </div>
              );
            })}
            {!requests.items.length && !requests.loading ? (
              <p className="px-4 py-10 text-center text-sm text-slate-500">Nessuna richiesta.</p>
            ) : null}
          </div>
        </Card>
      ) : null}

      {tab === "tests" ? (
        <Card>
          <DataTable
            columns={[
              { key: "code", label: "Codice" },
              { key: "name_key", label: "Esame", render: (row) => humanize(row.name_key) },
              { key: "specimen", label: "Campione" },
              { key: "unit", label: "Unità" },
              { key: "result_type", label: "Tipo risultato" },
              { key: "active", label: "Attivo", render: (row) => (row.active ? <Badge tone="success">Sì</Badge> : <Badge tone="neutral">No</Badge>) },
              {
                key: "ranges",
                label: "",
                align: "right",
                render: (row) => (
                  <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setRangeFor(row)}>
                    Intervalli
                  </button>
                ),
              },
            ]}
            rows={tests.items}
            loading={tests.loading}
            error={tests.error}
            emptyTitle="Nessun esame a catalogo"
          />
        </Card>
      ) : null}

      {tab === "series" ? (
        <Card className="p-5">
          <label className="field-label" htmlFor="patient-series">ID paziente</label>
          <input id="patient-series" value={patientQuery} onChange={(event) => setPatientQuery(event.target.value)} className="field-input" placeholder="Incolla l'ID del paziente" />
          {series.loading ? <p className="mt-3 text-sm text-slate-500">Caricamento…</p> : null}
          {series.error ? <div className="mt-3"><ErrorAlert error={series.error} /></div> : null}
          {Array.isArray(series.data) && series.data.length ? (
            <div className="mt-3 space-y-1 text-sm">
              {series.data.map((point, index) => (
                <div key={index} className="flex justify-between border-b border-slate-100 py-1">
                  <span>{point.test_code} · {humanize(point.name_key)}</span>
                  <span>{point.value_numeric ?? point.value_text} {point.unit} {point.flag !== "NORMAL" ? `(${point.flag})` : ""}</span>
                </div>
              ))}
            </div>
          ) : null}
        </Card>
      ) : null}

      <ActionDialog
        open={requestOpen}
        title="Nuova richiesta di laboratorio"
        fields={requestFields(requestOptions)}
        submitLabel="Crea richiesta"
        size="lg"
        onClose={() => setRequestOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/lab/requests", payload);
          requests.reload();
        }}
      />

      <ActionDialog
        open={testOpen}
        title="Nuovo esame a catalogo"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name_key", label: "Nome" },
          { name: "specimen", label: "Campione" },
          { name: "unit", label: "Unità di misura" },
          { name: "result_type", label: "Tipo risultato", type: "select", options: ["NUMERIC", "TEXT", "BOOLEAN"] },
          { name: "active", label: "Attivo", type: "checkbox", defaultValue: true, checkboxLabel: "Disponibile" },
        ]}
        submitLabel="Crea esame"
        onClose={() => setTestOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/lab/tests", payload);
          tests.reload();
        }}
      />

      <ActionDialog
        open={Boolean(rangeFor)}
        title={`Intervalli di riferimento · ${rangeFor?.code ?? ""}`}
        fields={[
          { name: "sex", label: "Sesso", type: "select", options: ["M", "F", "X", "U"] },
          { name: "age_min", label: "Età minima", type: "number" },
          { name: "age_max", label: "Età massima", type: "number" },
          { name: "low", label: "Limite inferiore", type: "number" },
          { name: "high", label: "Limite superiore", type: "number" },
          { name: "critical_low", label: "Valore critico basso", type: "number" },
          { name: "critical_high", label: "Valore critico alto", type: "number" },
          { name: "unit", label: "Unità" },
        ]}
        submitLabel="Aggiungi intervallo"
        onClose={() => setRangeFor(null)}
        onSubmit={async (payload) => {
          await api.post(`/lab/tests/${rangeFor.id}/ranges`, payload);
          ranges.reload();
        }}
      >
        {ranges.items.length ? (
          <div className="mb-3 rounded-lg border border-slate-200 text-xs">
            <table className="w-full">
              <thead className="bg-slate-50">
                <tr>{["Sesso", "Età", "Intervallo", "Critici"].map((h) => <th key={h} className="px-2 py-1 text-left">{h}</th>)}</tr>
              </thead>
              <tbody>
                {ranges.items.map((range) => (
                  <tr key={range.id} className="border-t border-slate-100">
                    <td className="px-2 py-1">{range.sex ?? "*"}</td>
                    <td className="px-2 py-1">{range.age_min ?? 0}–{range.age_max ?? "∞"}</td>
                    <td className="px-2 py-1">{range.low ?? "—"}–{range.high ?? "—"} {range.unit}</td>
                    <td className="px-2 py-1">{range.critical_low ?? "—"} / {range.critical_high ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </ActionDialog>

      <ResultsDialog
        requestId={resultsFor?.id ?? null}
        onClose={() => setResultsFor(null)}
        onSaved={requests.reload}
      />

    </div>
  );
}
