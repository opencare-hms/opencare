// SPDX-License-Identifier: AGPL-3.0-or-later
import { useParams } from "react-router-dom";

import PageHeader from "../components/PageHeader.jsx";
import { Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { request } from "../lib/api.js";
import { formatDate } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";

export default function PatientQrPage() {
  const { patientId } = useParams();
  const { data, loading, error } = useAsync(() => request(`/patients/${patientId}/qr`), [patientId]);

  return (
    <div>
      <PageHeader
        backTo={`/pazienti/${patientId}`}
        backLabel="Cartella paziente"
        eyebrow="Identificazione"
        title="QR code, cartella e braccialetto"
        description="QR code del paziente da stampare sulla cartella clinica o sul braccialetto identificativo."
        actions={
          <Button onClick={() => window.print()} disabled={!data}>
            Stampa
          </Button>
        }
      />

      {loading ? (
        <Card>
          <LoadingBlock label="Generazione del QR code…" />
        </Card>
      ) : error ? (
        <Card className="p-4">
          <ErrorAlert error={error} />
        </Card>
      ) : (
        <div className="space-y-4">
          <Card className="print-card p-6">
            <p className="text-xs uppercase tracking-wide text-slate-500">Cartella clinica</p>
            <div className="mt-4 flex flex-wrap items-center gap-6">
              <div
                className="h-36 w-36 shrink-0 [&>svg]:h-full [&>svg]:w-full"
                dangerouslySetInnerHTML={{ __html: data.svg }}
              />
              <div>
                <p className="text-lg font-semibold text-slate-900">{data.full_name}</p>
                <p className="text-sm text-slate-600">Cartella {data.chart_number}</p>
                <p className="text-sm text-slate-600">Nato/a il {formatDate(data.birth_date)}</p>
                <p className="mt-2 font-mono text-[11px] text-slate-400">{data.payload}</p>
              </div>
            </div>
          </Card>

          <Card className="print-card p-6">
            <p className="text-xs uppercase tracking-wide text-slate-500">Braccialetto identificativo</p>
            <div className="mt-4 flex items-center gap-4 rounded-xl border-2 border-dashed border-slate-300 px-5 py-4">
              <div
                className="h-24 w-24 shrink-0 [&>svg]:h-full [&>svg]:w-full"
                dangerouslySetInnerHTML={{ __html: data.svg }}
              />
              <div className="min-w-0">
                <p className="truncate text-base font-semibold text-slate-900">{data.full_name}</p>
                <p className="text-sm text-slate-600">
                  {data.chart_number} · {formatDate(data.birth_date)}
                </p>
              </div>
            </div>
          </Card>

          <p className="text-xs text-slate-500">
            Usare la stampa del browser. Ritagliare lungo la linea tratteggiata per il braccialetto.
          </p>
        </div>
      )}
    </div>
  );
}
