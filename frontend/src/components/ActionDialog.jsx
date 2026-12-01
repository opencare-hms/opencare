// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";

import { describeError } from "../lib/api.js";
import {
  FormGrid,
  buildPayload,
  initialFormValues,
  missingRequired,
} from "./FormFields.jsx";
import Modal from "./Modal.jsx";
import { Alert, Button } from "./ui.jsx";

/**
 * Modale d'azione: raccoglie i campi dichiarati, valida gli obbligatori e
 * invoca `onSubmit(payload)`. Chiude solo se l'operazione va a buon fine.
 */
export default function ActionDialog({
  open,
  title,
  description,
  fields = [],
  initialValues,
  submitLabel = "Conferma",
  onSubmit,
  onClose,
  onValuesChange,
  size = "md",
  children,
}) {
  const [values, setValues] = useState(() => ({
    ...initialFormValues(fields),
    ...(initialValues ?? {}),
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (open) {
      setValues({ ...initialFormValues(fields), ...(initialValues ?? {}) });
      setError(null);
      setBusy(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => {
    onValuesChange?.(values);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [values]);

  function change(name, value) {
    setValues((previous) => ({ ...previous, [name]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setError(null);
    const missing = missingRequired(fields, values);
    if (missing.length) {
      setError(new Error(`Compilare i campi obbligatori: ${missing.join(", ")}.`));
      return;
    }
    let payload;
    try {
      payload = buildPayload(fields, values);
    } catch {
      setError(new Error("Uno dei campi JSON non è valido."));
      return;
    }
    setBusy(true);
    try {
      await onSubmit(payload);
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      title={title}
      description={description}
      onClose={busy ? () => {} : onClose}
      size={size}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="action-dialog-form" disabled={busy}>
            {busy ? "Salvataggio…" : submitLabel}
          </Button>
        </>
      }
    >
      <form id="action-dialog-form" onSubmit={submit} className="space-y-3">
        {children}
        {fields.length ? (
          <FormGrid fields={fields} values={values} onChange={change} />
        ) : null}
        {error ? (
          <Alert tone="error">
            {describeError(error)}
            {error?.details?.length ? (
              <ul className="mt-1 list-inside list-disc text-xs">
                {error.details.map((detail, index) => (
                  <li key={index}>
                    {(detail.loc ?? []).join(".")} — {detail.msg}
                  </li>
                ))}
              </ul>
            ) : null}
          </Alert>
        ) : null}
      </form>
    </Modal>
  );
}
