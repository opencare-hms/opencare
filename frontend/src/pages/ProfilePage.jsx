// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  Field,
  Spinner,
} from "../components/ui.jsx";
import { api, describeError } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { formatDateTime, humanize } from "../lib/format.js";

const MIN_PASSWORD_LENGTH = 12;

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [form, setForm] = useState({ current: "", next: "", confirm: "" });
  const [feedback, setFeedback] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  function update(field) {
    return (event) => setForm((current) => ({ ...current, [field]: event.target.value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setFeedback(null);

    if (form.next.length < MIN_PASSWORD_LENGTH) {
      setFeedback({
        tone: "error",
        message: `La nuova password deve contenere almeno ${MIN_PASSWORD_LENGTH} caratteri.`,
      });
      return;
    }
    if (form.next !== form.confirm) {
      setFeedback({ tone: "error", message: "Le due nuove password non coincidono." });
      return;
    }

    setSubmitting(true);
    try {
      await api.post("/auth/password/change", {
        current_password: form.current,
        new_password: form.next,
      });
      await refreshUser();
      setForm({ current: "", next: "", confirm: "" });
      setFeedback({
        tone: "success",
        message: "Password aggiornata. Le sessioni sugli altri dispositivi sono state revocate.",
      });
    } catch (err) {
      setFeedback({ tone: "error", message: describeError(err) });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="space-y-6 lg:col-span-2">
        <Card>
          <CardHeader title="Account" />
          <dl className="grid gap-x-6 gap-y-4 px-5 py-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Nome e cognome
              </dt>
              <dd className="mt-1 text-sm font-medium text-slate-900">{user?.full_name}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Nome utente
              </dt>
              <dd className="mt-1 font-mono text-sm text-slate-700">{user?.username}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Ruolo professionale
              </dt>
              <dd className="mt-1 text-sm text-slate-700">
                {humanize(user?.professional_role)}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Ultimo accesso
              </dt>
              <dd className="mt-1 text-sm text-slate-700">
                {formatDateTime(user?.last_login_at)}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Ruoli
              </dt>
              <dd className="mt-2 flex flex-wrap gap-2">
                {(user?.roles ?? []).length === 0 ? (
                  <span className="text-sm text-slate-500">Nessun ruolo assegnato</span>
                ) : (
                  user.roles.map((role) => (
                    <Badge key={role} tone="teal">
                      {humanize(role)}
                    </Badge>
                  ))
                )}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Reparti
              </dt>
              <dd className="mt-2 flex flex-wrap gap-2">
                {(user?.departments ?? []).length === 0 ? (
                  <span className="text-sm text-slate-500">Nessun reparto associato</span>
                ) : (
                  user.departments.map((department) => (
                    <Badge key={department.id} tone="neutral">
                      {department.name}
                    </Badge>
                  ))
                )}
              </dd>
            </div>
          </dl>
        </Card>

        <Card>
          <CardHeader
            title="Cambio password"
            description="La password deve essere diversa da quella attuale e lunga almeno 12 caratteri."
          />
          <form className="space-y-4 px-5 py-5" onSubmit={handleSubmit} noValidate>
            {feedback ? <Alert tone={feedback.tone}>{feedback.message}</Alert> : null}

            <Field label="Password attuale" htmlFor="current_password">
              <input
                id="current_password"
                type="password"
                className="field-input"
                autoComplete="current-password"
                required
                value={form.current}
                onChange={update("current")}
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Nuova password" htmlFor="new_password">
                <input
                  id="new_password"
                  type="password"
                  className="field-input"
                  autoComplete="new-password"
                  required
                  value={form.next}
                  onChange={update("next")}
                />
              </Field>
              <Field label="Conferma nuova password" htmlFor="confirm_password">
                <input
                  id="confirm_password"
                  type="password"
                  className="field-input"
                  autoComplete="new-password"
                  required
                  value={form.confirm}
                  onChange={update("confirm")}
                />
              </Field>
            </div>
            <div className="flex justify-end">
              <Button
                type="submit"
                disabled={submitting || !form.current || !form.next || !form.confirm}
              >
                {submitting ? <Spinner className="h-4 w-4 text-white" /> : null}
                Aggiorna password
              </Button>
            </div>
          </form>
        </Card>
      </div>

      <Card className="h-fit">
        <CardHeader title="Permessi" />
        <div className="px-5 py-4">
          <p className="text-3xl font-semibold tracking-tight text-slate-900">
            {(user?.permissions ?? []).length}
          </p>
          <p className="mt-1 text-sm text-slate-500">
            permessi attivi assegnati ai ruoli dell'utente.
          </p>
          <details className="mt-4">
            <summary className="cursor-pointer text-sm font-medium text-teal-700 hover:text-teal-800">
              Mostra elenco
            </summary>
            <ul className="mt-3 space-y-1">
              {(user?.permissions ?? []).map((permission) => (
                <li key={permission} className="font-mono text-xs text-slate-600">
                  {permission}
                </li>
              ))}
            </ul>
          </details>
        </div>
      </Card>
    </div>
  );
}
