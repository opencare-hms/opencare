// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { Link } from "react-router-dom";

import DataTable from "../components/DataTable.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { CLINICAL_CONDITIONS, LOCATION_TYPES } from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";

export default function WherePage() {
  const [tab, setTab] = useState("search");
  const [term, setTerm] = useState("");
  const [submitted, setSubmitted] = useState("");

  const locate = useAsync(
    () => (submitted ? request(`/status/locate?q=${encodeURIComponent(submitted)}`) : Promise.resolve(null)),
    [submitted],
  );
  const board = useAsync(() => request("/status/board"), []);
  const events = useList("/status/events", { limit: 30, enabled: tab === "events" });

  return (
    <div>
      <PageHeader
        title="Dove è ora"
        description="Posizione corrente dei pazienti in carico e storico degli spostamenti."
      />

      <Tabs
        tabs={[
          { id: "search", label: "Ricerca paziente" },
          { id: "board", label: "Board posizioni" },
          { id: "events", label: "Spostamenti" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "search" ? (
        <Card className="p-5">
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              setSubmitted(term.trim());
            }}
          >
            <div className="flex-1">
              <label className="field-label" htmlFor="locate">Paziente</label>
              <input id="locate" value={term} onChange={(event) => setTerm(event.target.value)} className="field-input" placeholder="Cognome, nome o numero di cartella" />
            </div>
            <Button type="submit">Cerca</Button>
          </form>

          {locate.loading ? <LoadingBlock /> : null}
          {locate.error ? <div className="mt-3"><ErrorAlert error={locate.error} /></div> : null}
          {locate.data?.matches?.length ? (
            <div className="mt-4 space-y-2">
              {locate.data.matches.map((match, index) => (
                <div key={index} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 px-4 py-3">
                  <div>
                    <p className="text-sm font-medium text-slate-900">
                      {(match.full_name ?? `${match.last_name ?? ""} ${match.first_name ?? ""}`.trim()) || match.chart_number}
                    </p>
                    <p className="text-xs text-slate-500">
                      Cartella {match.chart_number ?? "—"} · aggiornato {formatDateTime(match.updated_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone="teal">{LOCATION_TYPES[match.location_type] ?? humanize(match.location_type)}</Badge>
                    <Badge tone="neutral">{CLINICAL_CONDITIONS[match.clinical_condition]?.label ?? humanize(match.clinical_condition)}</Badge>
                    {match.patient_id ? (
                      <Link to={`/pazienti/${match.patient_id}`} className="text-xs font-semibold text-teal-700 hover:underline">
                        Cartella
                      </Link>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          ) : submitted && !locate.loading && !locate.error ? (
            <p className="mt-4 text-sm text-slate-500">Nessun paziente trovato per “{submitted}”.</p>
          ) : null}
        </Card>
      ) : null}

      {tab === "board" ? (
        <Card className="p-5">
          <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-5">
            {Object.entries(board.data?.by_location ?? {}).map(([location, count]) => (
              <div key={location} className="rounded-lg border border-slate-200 p-3">
                <p className="text-xs text-slate-500">{LOCATION_TYPES[location] ?? humanize(location)}</p>
                <p className="text-xl font-semibold text-slate-900">{count}</p>
              </div>
            ))}
          </div>
          <div className="mt-4">
            <DataTable
              columns={[
                { key: "chart_number", label: "Cartella", render: (row) => <span className="font-mono text-xs">{row.chart_number}</span> },
                { key: "full_name", label: "Paziente" },
                { key: "location_type", label: "Posizione", render: (row) => LOCATION_TYPES[row.location_type] ?? humanize(row.location_type) },
                { key: "department_id", label: "Reparto" },
                { key: "clinical_condition", label: "Condizioni", render: (row) => CLINICAL_CONDITIONS[row.clinical_condition]?.label ?? humanize(row.clinical_condition) },
              ]}
              rows={board.data?.patients ?? []}
              loading={board.loading}
              error={board.error}
              emptyTitle="Nessun paziente in carico"
            />
          </div>
        </Card>
      ) : null}

      {tab === "events" ? (
        <Card>
          <DataTable
            columns={[
              { key: "chart_number", label: "Cartella" },
              { key: "location_type", label: "Posizione", render: (row) => LOCATION_TYPES[row.location_type] ?? humanize(row.location_type) },
              { key: "source_event", label: "Evento" },
              { key: "from_at", label: "Dal", render: (row) => formatDateTime(row.from_at) },
              { key: "to_at", label: "Al", render: (row) => (row.to_at ? formatDateTime(row.to_at) : "in corso") },
            ]}
            rows={events.items}
            loading={events.loading}
            error={events.error}
            emptyTitle="Nessuno spostamento"
          />
        </Card>
      ) : null}
    </div>
  );
}
