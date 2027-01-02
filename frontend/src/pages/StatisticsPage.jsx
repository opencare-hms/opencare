// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { request } from "../lib/api.js";
import { downloadFile } from "../lib/download.js";
import { formatDate, formatMinutes, formatNumber, formatPercent, humanize, todayIso } from "../lib/format.js";
import { ER_STATES, TRIAGE } from "../lib/status.js";
import { useAsync } from "../lib/useList.js";

const TABS = [
  { id: "admissions", label: "Ricoveri" },
  { id: "er", label: "Pronto soccorso" },
  { id: "diagnoses", label: "Diagnosi" },
  { id: "mortality", label: "Mortalità" },
  { id: "performance", label: "Indicatori" },
];

function Bars({ rows, max, formatter = (value) => value }) {
  return (
    <div className="space-y-2">
      {rows.map((row) => (
        <div key={row.label}>
          <div className="flex justify-between text-sm">
            <span className="text-slate-700">{row.label}</span>
            <span className="font-medium text-slate-900">{formatter(row.value)}</span>
          </div>
          <div className="mt-1 h-1.5 rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-teal-500" style={{ width: `${Math.min(100, (row.value / (max || 1)) * 100)}%` }} />
          </div>
        </div>
      ))}
      {!rows.length ? <p className="text-sm text-slate-500">Nessun dato nel periodo.</p> : null}
    </div>
  );
}

export default function StatisticsPage() {
  const [tab, setTab] = useState("admissions");
  const [start, setStart] = useState(todayIso().slice(0, 8) + "01");
  const [end, setEnd] = useState(todayIso());

  const { data, loading, error } = useAsync(
    () => request(`/stats/${tab}?start=${start}&end=${end}`),
    [tab, start, end],
  );

  return (
    <div>
      <PageHeader
        title="Statistiche"
        description="Indicatori di attività per periodo, con export CSV e PDF."
        actions={
          tab === "performance" ? null : (
            <>
              <Button variant="secondary" onClick={() => downloadFile(`/stats/export?report=${tab}&format=csv&start=${start}&end=${end}`, `statistiche-${tab}.csv`)}>
                Esporta CSV
              </Button>
              <Button variant="secondary" onClick={() => downloadFile(`/stats/export?report=${tab}&format=pdf&start=${start}&end=${end}`, `statistiche-${tab}.pdf`)}>
                Esporta PDF
              </Button>
            </>
          )
        }
      />

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div><label className="field-label" htmlFor="start">Dal</label><input id="start" type="date" value={start} onChange={(e) => setStart(e.target.value)} className="field-input" /></div>
        <div><label className="field-label" htmlFor="end">Al</label><input id="end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} className="field-input" /></div>
        {data?.period ? <Badge tone="neutral">{formatDate(data.period.start ?? start)} → {formatDate(data.period.end ?? end)}</Badge> : null}
      </div>

      <Tabs tabs={TABS} value={tab} onChange={setTab} />

      {loading ? (
        <Card><LoadingBlock /></Card>
      ) : error ? (
        <Card className="p-5"><ErrorAlert error={error} /></Card>
      ) : tab === "admissions" ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Ricoveri" value={formatNumber(data?.admissions)} />
            <StatCard label="Dimissioni" value={formatNumber(data?.discharges)} />
            <StatCard label="Degenza media" value={`${data?.average_los_days ?? "—"} gg`} />
            <StatCard label="Reparti" value={(data?.by_department ?? []).length} />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Ricoveri per reparto</h2>
              <div className="mt-3">
                <Bars
                  rows={(data?.by_department ?? []).map((row) => ({ label: row.name ?? row.code, value: row.admissions }))}
                  max={Math.max(0, ...(data?.by_department ?? []).map((row) => row.admissions ?? 0))}
                />
              </div>
            </Card>
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Occupazione letti</h2>
              <div className="mt-3 space-y-2">
                {(data?.occupancy ?? []).map((row) => (
                  <div key={row.code}>
                    <div className="flex justify-between text-sm">
                      <span>{row.name}</span>
                      <span className="text-slate-500">{row.occupied}/{row.beds} · {formatPercent(row.rate)}</span>
                    </div>
                    <div className="mt-1 h-1.5 rounded-full bg-slate-100">
                      <div className={`h-full rounded-full ${row.rate >= 0.9 ? "bg-rose-500" : "bg-teal-500"}`} style={{ width: `${Math.min(100, Math.round((row.rate ?? 0) * 100))}%` }} />
                    </div>
                  </div>
                ))}
                {!(data?.occupancy ?? []).length ? <p className="text-sm text-slate-500">Nessun dato.</p> : null}
              </div>
            </Card>
          </div>
        </div>
      ) : tab === "er" ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Accessi" value={formatNumber(data?.accesses)} />
            <StatCard label="Permanenza media" value={formatMinutes(data?.average_stay_minutes)} />
            <StatCard label="Chiusure" value={formatNumber(data?.closures)} />
            <StatCard label="Stati rilevati" value={(data?.by_state ?? []).length} />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Distribuzione per triage</h2>
              <div className="mt-3 space-y-2">
                {(data?.by_triage ?? []).map((row) => (
                  <div key={row.current_triage_code} className="flex items-center justify-between text-sm">
                    <span className={`rounded px-2 py-0.5 text-xs font-bold ${TRIAGE[row.current_triage_code]?.chip ?? "bg-slate-100"}`}>
                      {TRIAGE[row.current_triage_code]?.label ?? row.current_triage_code}
                    </span>
                    <span className="font-medium">{row.count}</span>
                  </div>
                ))}
                {!(data?.by_triage ?? []).length ? <p className="text-sm text-slate-500">Nessun triage nel periodo.</p> : null}
              </div>
            </Card>
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Esiti per stato</h2>
              <div className="mt-3 space-y-1 text-sm">
                {(data?.by_state ?? []).map((row) => (
                  <div key={row.state} className="flex justify-between border-b border-slate-100 py-1 last:border-b-0">
                    <span className="text-slate-600">{ER_STATES[row.state]?.label ?? humanize(row.state)}</span>
                    <span className="font-medium">{row.count}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      ) : tab === "diagnoses" ? (
        <Card>
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50">
              <tr>{["Codice", "Descrizione", "Sistema", "Casi"].map((h) => <th key={h} className="px-4 py-2 text-left text-[11px] uppercase tracking-wide text-slate-500">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.items ?? data?.by_code ?? []).map((row, index) => (
                <tr key={index}>
                  <td className="px-4 py-2 font-mono text-xs">{row.code}</td>
                  <td className="px-4 py-2">{row.description ?? "—"}</td>
                  <td className="px-4 py-2">{row.coding_system ?? "ICD10"}</td>
                  <td className="px-4 py-2 font-medium">{row.count ?? row.cases ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!(data?.items ?? data?.by_code ?? []).length ? <p className="px-4 py-8 text-center text-sm text-slate-500">Nessuna diagnosi codificata nel periodo.</p> : null}
        </Card>
      ) : tab === "performance" ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Occupazione letti (ora)"
              value={formatPercent(data?.occupancy_rate_now)}
              hint={`${data?.beds_occupied_now ?? 0}/${data?.beds_total ?? 0} letti occupati`}
            />
            <StatCard
              label="Rotazione letti"
              value={data?.bed_turnover ?? "—"}
              hint={`${data?.discharges ?? 0} dimissioni nel periodo`}
            />
            <StatCard
              label="SDO complete"
              value={formatPercent(data?.sdo_complete_rate)}
              hint={`${data?.sdo_complete ?? 0} schede su ${data?.discharges ?? 0}`}
            />
            <StatCard
              label="Riammissioni"
              value={formatPercent(data?.readmission_rate)}
              hint={`${data?.readmissions ?? 0} dimessi riammessi`}
            />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Attività del periodo</h2>
              <dl className="mt-3 space-y-1.5 text-sm">
                <div className="flex justify-between"><dt className="text-slate-600">Ricoveri</dt><dd className="font-medium">{formatNumber(data?.admissions)}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-600">Dimissioni</dt><dd className="font-medium">{formatNumber(data?.discharges)}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-600">Degenza media</dt><dd className="font-medium">{data?.average_los_days ?? "—"} gg</dd></div>
              </dl>
            </Card>
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Qualità e follow-up</h2>
              <dl className="mt-3 space-y-1.5 text-sm">
                <div className="flex justify-between"><dt className="text-slate-600">Tasso di mortalità</dt><dd className="font-medium">{data?.mortality_rate !== undefined ? formatPercent(data.mortality_rate) : "—"}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-600">SDO complete</dt><dd className="font-medium">{data?.sdo_complete ?? 0}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-600">Riammissioni</dt><dd className="font-medium">{data?.readmissions ?? 0}</dd></div>
              </dl>
            </Card>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            <StatCard label="Decessi" value={formatNumber(data?.deaths)} />
            <StatCard label="Dimissioni" value={formatNumber(data?.discharges)} />
            <StatCard label="Tasso di mortalità" value={data?.rate !== undefined ? formatPercent(data.rate) : "—"} />
          </div>
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">Casi per reparto</h2>
            <div className="mt-3">
              <Bars
                rows={(data?.by_department ?? []).map((row) => ({ label: row.name ?? row.code, value: row.deaths ?? row.count ?? 0 }))}
                max={Math.max(0, ...(data?.by_department ?? []).map((row) => row.deaths ?? row.count ?? 0))}
              />
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
