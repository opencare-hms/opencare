// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { ErrorAlert, Field, Spinner } from "../components/ui.jsx";
import { IconHospital, IconShield } from "../components/icons.jsx";
import { useAuth } from "../lib/auth.jsx";

export default function LoginPage() {
  const { status, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [structureCode, setStructureCode] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === "loading") {
    return (
      <div
        className="flex min-h-screen items-center justify-center"
        style={{ background: "linear-gradient(180deg, #5a86bd 0%, #1b4f8f 100%)" }}
      >
        <div className="retro-window px-4 py-3">
          <Spinner className="h-6 w-6" />
        </div>
      </div>
    );
  }

  if (status === "authenticated") {
    return <Navigate to={location.state?.from ?? "/"} replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await signIn(structureCode.trim().toUpperCase(), username.trim(), password);
      navigate(location.state?.from ?? "/", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="flex min-h-screen flex-col items-center justify-center gap-2 p-3"
      style={{ background: "linear-gradient(180deg, #5a86bd 0%, #1b4f8f 100%)" }}
    >
      <div className="retro-window w-full max-w-[380px]">
        <div className="retro-titlebar flex items-center justify-between gap-2 px-1.5 py-[3px]">
          <span className="flex items-center gap-1.5 text-[12px] font-bold">
            <IconHospital className="h-4 w-4" />
            OpenCare — Accesso al sistema
          </span>
          <div className="flex items-center gap-[3px]" aria-hidden="true">
            <span className="win-button">_</span>
            <span className="win-button">□</span>
            <span className="win-button bg-[#c0392b] text-white">×</span>
          </div>
        </div>

        <div className="bg-[#ece9d8] p-3">
          <div className="retro-inset mb-3 flex items-center gap-2 p-2">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center border border-[#808080] bg-[#dbe4f1] text-[#0a246a]">
              <IconShield className="h-5 w-5" />
            </span>
            <div className="leading-tight">
              <p className="text-[13px] font-bold text-black">Gestionale ospedaliero</p>
              <p className="text-[10px] uppercase tracking-wide text-[#3b3a35]">
                Versione 2.0 · AGPL-3.0-or-later
              </p>
            </div>
          </div>

          <form className="space-y-2.5" onSubmit={handleSubmit} noValidate>
            <ErrorAlert error={error} />

            <Field label="Codice struttura" htmlFor="structure_code">
              <input
                id="structure_code"
                name="structure_code"
                className="field-input font-mono uppercase"
                autoComplete="organization"
                autoFocus
                required
                maxLength={16}
                placeholder="es. SETUP01"
                value={structureCode}
                onChange={(event) => setStructureCode(event.target.value)}
              />
            </Field>

            <Field label="Nome utente" htmlFor="username">
              <input
                id="username"
                name="username"
                className="field-input"
                autoComplete="username"
                required
                value={username}
                onChange={(event) => setUsername(event.target.value)}
              />
            </Field>

            <Field label="Password" htmlFor="password">
              <input
                id="password"
                name="password"
                type="password"
                className="field-input"
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </Field>

            <button
              type="submit"
              className="btn btn-primary w-full"
              disabled={
                submitting ||
                !structureCode.trim() ||
                !username.trim() ||
                !password
              }
            >
              {submitting ? <Spinner className="h-3.5 w-3.5 text-white" /> : null}
              {submitting ? "Accesso in corso…" : "Entra"}
            </button>
          </form>

          <p className="mt-3 border-t border-[#c9c5b9] pt-2 text-[10px] leading-snug text-[#3b3a35]">
            Gli accessi e le modifiche ai dati sanitari vengono registrati
            nell'audit log ai sensi del GDPR.
          </p>
        </div>

        <div className="flex items-center justify-between border-t border-[#a0a0a0] bg-[#ece9d8] px-2 py-[2px] text-[10px] text-[#2a2926] shadow-[inset_0_1px_0_#fff]">
          <span>Premere «Entra» per accedere</span>
          <span className="tabular-nums">v2.0</span>
        </div>
      </div>

      <p className="text-[10px] text-white/85">
        Software libero distribuito con licenza AGPL-3.0-or-later.
      </p>
    </div>
  );
}
