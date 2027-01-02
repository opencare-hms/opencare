// SPDX-License-Identifier: AGPL-3.0-or-later
import { useMemo, useState } from "react";

import { Button } from "./ui.jsx";
import { request } from "../lib/api.js";
import { useAsync } from "../lib/useList.js";

/**
 * Categorie aggiuntive di referti e lettere di dimissione:
 * - Prossimi appuntamenti (data, ora, descrizione)
 * - Farmaci scelti dal catalogo della farmacia (con dose e quantita)
 *
 * `value` = { appointments: [...], drugs: [...] }; `onChange(next)`.
 */
export default function ReportExtras({ value, onChange, disabled = false }) {
  const appointments = value?.appointments ?? [];
  const drugs = value?.drugs ?? [];
  const [selectedCode, setSelectedCode] = useState("");
  const [dosage, setDosage] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [drugFilter, setDrugFilter] = useState("");

  const catalog = useAsync(() => request("/reference/drugs"), []);
  const items = useMemo(() => {
    const rows = Array.isArray(catalog.data)
      ? catalog.data
      : (catalog.data?.items ?? []);
    const needle = drugFilter.trim().toLowerCase();
    return rows
      .filter((item) => item.active !== false)
      .filter(
        (item) =>
          !needle ||
          String(item.name ?? "").toLowerCase().includes(needle) ||
          String(item.code ?? "").toLowerCase().includes(needle),
      )
      .sort((a, b) => String(a.name).localeCompare(String(b.name), "it"));
  }, [catalog.data, drugFilter]);

  function updateAppointments(next) {
    onChange?.({ appointments: next, drugs });
  }

  function updateDrugs(next) {
    onChange?.({ appointments, drugs: next });
  }

  function addAppointment() {
    updateAppointments([...appointments, { date: "", time: "", description: "" }]);
  }

  function changeAppointment(index, field, next) {
    updateAppointments(
      appointments.map((item, i) => (i === index ? { ...item, [field]: next } : item)),
    );
  }

  function removeAppointment(index) {
    updateAppointments(appointments.filter((_, i) => i !== index));
  }

  function addDrug() {
    const item = items.find((row) => row.code === selectedCode);
    if (!item) return;
    updateDrugs([
      ...drugs,
      {
        code: item.code,
        name: item.name,
        unit: item.unit ?? "",
        dosage: dosage.trim(),
        quantity: Math.max(1, Number(quantity) || 1),
      },
    ]);
    setSelectedCode("");
    setDosage("");
    setQuantity("1");
  }

  function changeDrug(index, field, next) {
    updateDrugs(
      drugs.map((item, i) => (i === index ? { ...item, [field]: next } : item)),
    );
  }

  function removeDrug(index) {
    updateDrugs(drugs.filter((_, i) => i !== index));
  }

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <div>
            <p className="text-sm font-semibold text-slate-800">Prossimi appuntamenti</p>
            <p className="text-[11px] text-slate-500">
              Date e prestazioni da indicare al paziente o al reparto.
            </p>
          </div>
          {!disabled ? (
            <Button variant="secondary" onClick={addAppointment}>
              Aggiungi appuntamento
            </Button>
          ) : null}
        </div>
        {appointments.length ? (
          <div className="space-y-2">
            {appointments.map((item, index) => (
              <div key={index} className="grid gap-2 sm:grid-cols-[140px_100px_1fr_auto]">
                <input
                  type="date"
                  className="field-input"
                  value={item.date ?? ""}
                  disabled={disabled}
                  onChange={(event) => changeAppointment(index, "date", event.target.value)}
                />
                <input
                  type="time"
                  className="field-input"
                  value={item.time ?? ""}
                  disabled={disabled}
                  onChange={(event) => changeAppointment(index, "time", event.target.value)}
                />
                <input
                  type="text"
                  className="field-input"
                  placeholder="Prestazione, reparto, note…"
                  value={item.description ?? ""}
                  disabled={disabled}
                  onChange={(event) =>
                    changeAppointment(index, "description", event.target.value)
                  }
                />
                {!disabled ? (
                  <button
                    type="button"
                    className="text-xs font-medium text-rose-600 hover:underline"
                    onClick={() => removeAppointment(index)}
                  >
                    Rimuovi
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">Nessun appuntamento inserito.</p>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
        <div className="mb-2">
          <p className="text-sm font-semibold text-slate-800">Farmaci</p>
          <p className="text-[11px] text-slate-500">
            Scegli dal magazzino della farmacia; indica dose e quantita.
          </p>
        </div>

        {!disabled ? (
          <div className="mb-3 grid gap-2 sm:grid-cols-[1fr_140px_160px_100px_auto]">
            <input
              type="text"
              className="field-input"
              placeholder="Cerca farmaco o codice…"
              value={drugFilter}
              onChange={(event) => setDrugFilter(event.target.value)}
            />
            <select
              className="field-input"
              value={selectedCode}
              onChange={(event) => setSelectedCode(event.target.value)}
            >
              <option value="">— Farmaco —</option>
              {items.map((item) => (
                <option key={item.id ?? item.code} value={item.code}>
                  {item.name}
                </option>
              ))}
            </select>
            <input
              type="text"
              className="field-input"
              placeholder="Dose (es. 1 cp/die)"
              value={dosage}
              onChange={(event) => setDosage(event.target.value)}
            />
            <input
              type="number"
              min="1"
              className="field-input"
              placeholder="Q.tà"
              value={quantity}
              onChange={(event) => setQuantity(event.target.value)}
            />
            <Button variant="secondary" onClick={addDrug} disabled={!selectedCode}>
              Aggiungi
            </Button>
          </div>
        ) : null}

        {drugs.length ? (
          <div className="space-y-2">
            {drugs.map((item, index) => (
              <div key={`${item.code}-${index}`} className="grid gap-2 sm:grid-cols-[1fr_160px_90px_auto]">
                <div className="field-input flex items-center bg-slate-100">
                  <span className="truncate">
                    {item.name}
                    {item.code ? (
                      <span className="ml-2 font-mono text-[11px] text-slate-500">
                        {item.code}
                      </span>
                    ) : null}
                  </span>
                </div>
                <input
                  type="text"
                  className="field-input"
                  placeholder="Dose"
                  value={item.dosage ?? ""}
                  disabled={disabled}
                  onChange={(event) => changeDrug(index, "dosage", event.target.value)}
                />
                <input
                  type="number"
                  min="1"
                  className="field-input"
                  value={item.quantity ?? 1}
                  disabled={disabled}
                  onChange={(event) =>
                    changeDrug(index, "quantity", Math.max(1, Number(event.target.value) || 1))
                  }
                />
                {!disabled ? (
                  <button
                    type="button"
                    className="text-xs font-medium text-rose-600 hover:underline"
                    onClick={() => removeDrug(index)}
                  >
                    Rimuovi
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">Nessun farmaco inserito.</p>
        )}
      </div>
    </div>
  );
}
