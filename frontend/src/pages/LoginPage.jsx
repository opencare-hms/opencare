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
      <div className="flex min-h-screen items-center justify-center bg-slate-100">
        <Spinner className="h-6 w-6 text-teal-600" />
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
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-8">
      <div className="w-full max-w-[400px]">
        <div className="mb-6 flex items-center justify-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-600 text-white shadow-md">
            <IconHospital className="h-6 w-6" />
          </span>
          <div>
            <p className="text-lg font-semibold leading-tight text-slate-900">OpenCare</p>
            <p className="text-xs text-slate-500">Gestionale ospedaliero</p>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-lg">
          <div className="mb-5 flex items-center gap-2.5 rounded-lg bg-slate-50 px-3 py-2.5">
            <IconShield className="h-4 w-4 shrink-0 text-teal-700" />
            <p className="text-xs text-slate-600">
              Accesso riservato agli operatori autorizzati. Ogni accesso viene
              registrato nel registro di audit.
            </p>
          </div>

          <form className="space-y-4" onSubmit={handleSubmit} noValidate>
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
              {submitting ? <Spinner className="h-4 w-4 text-white" /> : null}
              {submitting ? "Accesso in corso…" : "Accedi"}
            </button>
          </form>
        </div>

        <p className="mt-6 text-center text-[11px] text-slate-500">
          Software libero distribuito con licenza AGPL-3.0-or-later · v2.0
        </p>
      </div>
    </div>
  );
}
