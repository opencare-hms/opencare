// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { Link } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import { Card, ErrorAlert, LoadingBlock, Badge } from "../components/ui.jsx";
import {
  IconAmbulance,
  IconArrowRight,
  IconBed,
  IconPlus,
  IconUsers,
} from "../components/icons.jsx";
import { api, request } from "../lib/api.js";
import {
  formatDate,
  formatDateTime,
  formatMinutes,
  formatPercent,
  humanize,
  todayIso,
} from "../lib/format.js";
import { useAsync } from "../lib/useList.js";
import { ER_STATES, TRIAGE, TRIAGE_ORDER } from "../lib/status.js";

function TriageChip({ code }) {
  const info = TRIAGE[code];
  return (
    <span
      className={`inline-flex min-w-[26px] justify-center rounded px-1.5 py-0.5 text-[11px] font-bold ${
        info?.chip ?? "bg-slate-100 text-slate-600"
      }`}
      title={info?.label ?? "Non assegnato"}
    >
      {code ?? "—"}
    </span>
  );
}

const WIDGET_OPTIONS = [
  { value: "stats", label: "Indicatori principali" },
  { value: "er_board", label: "Pronto soccorso — priorità di triage" },
  { value: "departments", label: "Occupazione reparti" },
  { value: "triage", label: "Triage in PS" },
  { value: "states", label: "Stati del percorso PS" },
  { value: "quick_actions", label: "Azioni rapide" },
  { value: "bulletin", label: "Bacheca e comunicazioni" },
];

export default function DashboardPage() {
  const today = todayIso();
  const [customizeOpen, setCustomizeOpen] = useState(false);
  const { data, loading, error, reload } = useAsync(async () => {
    const [er, admissions, board, erBoard, dashboard, bulletin] = await Promise.all([
      request(`/stats/er?start=${today}&end=${today}`),
      request(`/stats/admissions?start=${today}&end=${today}`),
      request("/adt/board"),
      request("/er/board"),
      request("/me/dashboard"),
      request("/collab/bulletin?limit=5").catch(() => []),
    ]);
    return { er, admissions, board, erBoard, dashboard, bulletin };
  }, [today]);

  if (loading) {
    return (
      <Card>
        <LoadingBlock label="Caricamento della situazione operativa…" />
      </Card>
    );
  }

  if (error) {
    return (
      <Card className="p-5">
        <ErrorAlert error={error} />
        <button
          type="button"
          onClick={reload}
          className="mt-3 text-sm font-semibold text-teal-700 hover:underline"
        >
          Riprova
        </button>
      </Card>
    );
  }

  const widgets = data.dashboard?.widgets ?? WIDGET_OPTIONS.map((item) => item.value);
  const show = (key) => widgets.includes(key);
  const departments = data.board ?? [];
  const bedsTotal = departments.reduce((sum, dept) => sum + (dept.total_beds ?? 0), 0);
  const bedsOccupied = departments.reduce(
    (sum, dept) => sum + (dept.occupied_beds ?? 0),
    0,
  );
  const bedsAvailable = departments.reduce(
    (sum, dept) => sum + (dept.available_beds ?? 0),
    0,
  );

  const waiting = [...(data.erBoard?.accesses ?? [])]
    .filter((access) => !["ADMITTED", "DISCHARGED", "TRANSFERRED", "DECEASED"].includes(access.state))
    .sort((a, b) => {
      const orderA = TRIAGE_ORDER.indexOf(a.triage_code);
      const orderB = TRIAGE_ORDER.indexOf(b.triage_code);
      const rankA = orderA === -1 ? 99 : orderA;
      const rankB = orderB === -1 ? 99 : orderB;
      if (rankA !== rankB) return rankA - rankB;
      return (b.waiting_minutes ?? 0) - (a.waiting_minutes ?? 0);
    })
    .slice(0, 8);

  return (
    <div>
      <PageHeader
        eyebrow={formatDate(today)}
        title="Situazione operativa"
        description="Accessi, ricoveri e occupazione dei letti in tempo reale."
        actions={
          <>
            <Link to="/pronto-soccorso?nuovo=1" className="btn btn-secondary">
              <IconAmbulance className="h-4 w-4" />
              Nuovo accesso PS
            </Link>
            <Link to="/ricoveri?nuovo=1" className="btn btn-primary">
              <IconPlus className="h-4 w-4" />
              Nuovo ricovero
            </Link>
            <button
              type="button"
              onClick={() => setCustomizeOpen(true)}
              className="btn btn-secondary"
            >
              Personalizza
            </button>
          </>
        }
      />

{show("stats") ? (
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Accessi in PS oggi"
          value={data.er?.accesses ?? 0}
          hint={`${data.er?.closures ?? 0} chiusure · permanenza media ${formatMinutes(
            data.er?.average_stay_minutes,
          )}`}
          icon={<IconAmbulance />}
        />
        <StatCard
          label="In attesa in PS"
          value={data.erBoard?.waiting_count ?? 0}
          hint={`${data.erBoard?.boarding_count ?? 0} in attesa di ricovero`}
          tone={(data.erBoard?.waiting_count ?? 0) > 10 ? "warning" : "default"}
        />
        <StatCard
          label="Ricoverati"
          value={data.admissions?.admissions ?? bedsOccupied}
          hint={`${data.admissions?.discharges ?? 0} dimissioni oggi · degenza media ${
            data.admissions?.average_los_days ?? "—"
          } gg`}
          icon={<IconUsers />}
        />
        <StatCard
          label="Letti"
          value={`${bedsOccupied}/${bedsTotal}`}
          hint={`${bedsAvailable} disponibili · occupazione ${formatPercent(
            bedsTotal ? bedsOccupied / bedsTotal : null,
          )}`}
          tone={bedsTotal && bedsOccupied / bedsTotal > 0.9 ? "warning" : "default"}
          icon={<IconBed />}
        />
      </div>
) : null}

      <div className="mt-5 grid gap-4 xl:grid-cols-5">
        <Card className={`xl:col-span-3${show("er_board") ? "" : " hidden"}`}>
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Pronto soccorso — priorità di triage
            </h2>
            <Link
              to="/pronto-soccorso"
              className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
            >
              Board completo
              <IconArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {waiting.length ? (
            <ul className="divide-y divide-slate-100">
              {waiting.map((access) => (
                <li key={access.id}>
                  <Link
                    to={`/pronto-soccorso/${access.id}`}
                    className="flex items-center gap-3 px-5 py-2.5 hover:bg-slate-50"
                  >
                    <TriageChip code={access.triage_code} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-slate-900">
                        {access.patient_name ?? "Accesso anonimo"}
                      </span>
                      <span className="block text-xs text-slate-500">
                        {access.access_number} · {humanize(access.state)}
                        {access.room_code ? ` · stanza ${access.room_code}` : ""}
                      </span>
                    </span>
                    <span
                      className={`text-right text-xs ${
                        access.overdue ? "font-semibold text-rose-700" : "text-slate-500"
                      }`}
                    >
                      {formatMinutes(access.waiting_minutes)}
                      {access.overdue ? " · oltre soglia" : ""}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="px-5 py-8 text-center text-sm text-slate-500">
              Nessun paziente in attesa.
            </p>
          )}
        </Card>

        <Card className={`xl:col-span-2${show("departments") ? "" : " hidden"}`}>
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Occupazione reparti</h2>
            <Link
              to="/ricoveri"
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              Board letti
            </Link>
          </div>
          <ul className="divide-y divide-slate-100">
            {departments.slice(0, 7).map((dept) => {
              const rate = dept.total_beds ? dept.occupied_beds / dept.total_beds : 0;
              return (
                <li key={dept.id} className="px-5 py-2.5">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-slate-800">{dept.name}</span>
                    <span className="text-xs text-slate-500">
                      {dept.occupied_beds}/{dept.total_beds}
                    </span>
                  </div>
                  <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${
                        rate >= 0.9 ? "bg-rose-500" : rate >= 0.75 ? "bg-amber-500" : "bg-teal-500"
                      }`}
                      style={{ width: `${Math.min(100, Math.round(rate * 100))}%` }}
                    />
                  </div>
                </li>
              );
            })}
            {!departments.length ? (
              <li className="px-5 py-8 text-center text-sm text-slate-500">
                Nessun reparto configurato.
              </li>
            ) : null}
          </ul>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-3">
        <Card className={`p-4${show("triage") ? "" : " hidden"}`}>
          <h3 className="text-sm font-semibold text-slate-900">Triage in PS</h3>
          <div className="mt-3 flex flex-wrap gap-2">
            {TRIAGE_ORDER.map((code) => (
              <span
                key={code}
                className={`inline-flex items-center gap-2 rounded-full px-2.5 py-1 text-xs font-medium ${
                  TRIAGE[code].chip
                }`}
              >
                {TRIAGE[code].label}
                <span className="font-bold">
                  {data.erBoard?.counts_by_color?.[code] ?? 0}
                </span>
              </span>
            ))}
          </div>
        </Card>

        <Card className={`p-4${show("states") ? "" : " hidden"}`}>
          <h3 className="text-sm font-semibold text-slate-900">Stati del percorso PS</h3>
          <ul className="mt-2 space-y-1 text-sm">
            {(data.er?.by_state ?? []).slice(0, 5).map((entry) => (
              <li key={entry.state} className="flex justify-between">
                <span className="text-slate-600">
                  {ER_STATES[entry.state]?.label ?? humanize(entry.state)}
                </span>
                <Badge tone="neutral">{entry.count}</Badge>
              </li>
            ))}
            {!(data.er?.by_state ?? []).length ? (
              <li className="text-sm text-slate-500">Nessun accesso oggi.</li>
            ) : null}
          </ul>
        </Card>

        <Card className={`p-4${show("quick_actions") ? "" : " hidden"}`}>
          <h3 className="text-sm font-semibold text-slate-900">Azioni rapide</h3>
          <div className="mt-3 flex flex-col gap-2 text-sm">
            <Link to="/pazienti" className="text-teal-700 hover:underline">
              Anagrafica pazienti
            </Link>
            <Link to="/laboratorio" className="text-teal-700 hover:underline">
              Richieste di laboratorio
            </Link>
            <Link to="/referti" className="text-teal-700 hover:underline">
              Referti da firmare
            </Link>
            <Link to="/dove" className="text-teal-700 hover:underline">
              Dove si trova un paziente
            </Link>
            <Link to="/comunicazioni" className="text-teal-700 hover:underline">
              Chat e bacheca
            </Link>
            <Link to="/terapia-intensiva" className="text-teal-700 hover:underline">
              Terapia intensiva
            </Link>
          </div>
        </Card>

        <Card className={`p-4 md:col-span-3${show("bulletin") ? "" : " hidden"}`}>
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Bacheca e comunicazioni</h3>
            <Link to="/comunicazioni" className="text-xs font-semibold text-teal-700 hover:underline">
              Apri
            </Link>
          </div>
          <ul className="mt-2 space-y-1.5 text-sm">
            {(data.bulletin ?? []).map((post) => (
              <li key={post.id} className="flex items-start justify-between gap-3">
                <span className="min-w-0">
                  <span className="block truncate font-medium text-slate-800">{post.title}</span>
                  <span className="block text-xs text-slate-500">
                    {post.author_name ?? "Utente"} · {formatDateTime(post.created_at)}
                  </span>
                </span>
                {post.pinned ? <Badge tone="warning">In evidenza</Badge> : null}
              </li>
            ))}
            {!(data.bulletin ?? []).length ? (
              <li className="text-sm text-slate-500">Nessun avviso in bacheca.</li>
            ) : null}
          </ul>
        </Card>
      </div>

      <ActionDialog
        open={customizeOpen}
        title="Personalizza dashboard"
        description="Scegliere i riquadri da mostrare nella propria dashboard."
        initialValues={{ widgets }}
        fields={[
          {
            name: "widgets",
            label: "Riquadri",
            type: "multiselect",
            options: WIDGET_OPTIONS,
            size: 7,
            full: true,
          },
        ]}
        submitLabel="Salva"
        onClose={() => setCustomizeOpen(false)}
        onSubmit={async (payload) => {
          await api.put("/me/dashboard", { widgets: payload.widgets });
          reload();
        }}
      />
    </div>
  );
}
