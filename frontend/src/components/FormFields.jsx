// SPDX-License-Identifier: AGPL-3.0-or-later

/**
 * Campi di form dichiarativi. Ogni campo:
 * { name, label, type, required, hint, options, placeholder, defaultValue,
 *   full, step, min, max, rows }
 */
export function FormField({ field, value, onChange, id }) {
  const common = {
    id,
    name: field.name,
    value: value ?? "",
    onChange: (event) =>
      onChange(field.type === "checkbox" ? event.target.checked : event.target.value),
    className: "field-input",
    placeholder: field.placeholder ?? "",
  };

  let control;
  if (field.type === "select") {
    control = (
      <select {...common}>
        <option value="">—</option>
        {(field.options ?? []).map((option) => {
          const optionValue = typeof option === "string" ? option : option.value;
          const optionLabel = typeof option === "string" ? option : option.label;
          return (
            <option key={optionValue} value={optionValue}>
              {optionLabel}
            </option>
          );
        })}
      </select>
    );
  } else if (field.type === "multiselect") {
    control = (
      <select
        {...common}
        multiple
        size={field.size ?? 6}
        className="field-input h-auto"
        value={Array.isArray(value) ? value : []}
        onChange={(event) =>
          onChange([...event.target.selectedOptions].map((option) => option.value))
        }
      >
        {(field.options ?? []).map((option) => {
          const optionValue = typeof option === "string" ? option : option.value;
          const optionLabel = typeof option === "string" ? option : option.label;
          return (
            <option key={optionValue} value={optionValue}>
              {optionLabel}
            </option>
          );
        })}
      </select>
    );
  } else if (field.type === "textarea") {
    control = (
      <textarea {...common} rows={field.rows ?? 3} />
    );
  } else if (field.type === "json") {
    control = (
      <textarea
        {...common}
        rows={field.rows ?? 4}
        spellCheck={false}
        className="field-input font-mono text-xs"
        placeholder={field.placeholder ?? '{ "chiave": "valore" }'}
      />
    );
  } else if (field.type === "checkbox") {
    control = (
      <label className="flex items-start gap-1.5 pt-[2px] text-[12px] text-[#1a1a1a]">
        <input
          id={id}
          name={field.name}
          type="checkbox"
          checked={Boolean(value)}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-[2px] h-3.5 w-3.5 shrink-0 border border-[#7f9db9] bg-white"
        />
        <span>{field.checkboxLabel ?? "Sì"}</span>
      </label>
    );
  } else if (field.type === "number") {
    control = (
      <input
        {...common}
        type="number"
        step={field.step ?? "any"}
        min={field.min}
        max={field.max}
      />
    );
  } else if (field.type === "date") {
    control = <input {...common} type="date" />;
  } else if (field.type === "time") {
    control = <input {...common} type="time" />;
  } else if (field.type === "datetime") {
    control = <input {...common} type="datetime-local" />;
  } else if (field.type === "password") {
    control = <input {...common} type="password" autoComplete="new-password" />;
  } else {
    control = <input {...common} type="text" maxLength={field.maxLength} />;
  }

  return (
    <div className={field.full ? "sm:col-span-2" : ""}>
      {field.type === "checkbox" ? null : (
        <label className="field-label" htmlFor={id}>
          {field.label}
          {field.required ? <span className="ml-1 text-rose-600">*</span> : null}
        </label>
      )}
      {control}
      {field.hint ? (
        <p className="mt-0.5 text-[10px] leading-snug text-[#3b3a35]">{field.hint}</p>
      ) : null}
    </div>
  );
}

export function FormGrid({ fields, values, onChange, columns = 2 }) {
  return (
    <div className={`grid gap-2.5 ${columns === 1 ? "" : "sm:grid-cols-2"}`}>
      {fields.map((field) => (
        <FormField
          key={field.name}
          id={`field-${field.name}`}
          field={field}
          value={values[field.name]}
          onChange={(next) => onChange(field.name, next)}
        />
      ))}
    </div>
  );
}

export function initialFormValues(fields) {
  const values = {};
  for (const field of fields ?? []) {
    values[field.name] =
      field.defaultValue ??
      (field.type === "checkbox" ? false : field.type === "multiselect" ? [] : "");
  }
  return values;
}

export function missingRequired(fields, values) {
  return (fields ?? [])
    .filter((field) => {
      if (!field.required) return false;
      const value = values[field.name];
      return value === undefined || value === null || String(value).trim() === "";
    })
    .map((field) => field.label ?? field.name);
}

export function buildPayload(fields, values) {
  const payload = {};
  for (const field of fields ?? []) {
    const raw = values[field.name];
    const empty =
      raw === undefined ||
      raw === null ||
      (typeof raw === "string" && raw.trim() === "") ||
      (Array.isArray(raw) && raw.length === 0);
    if (empty) continue;

    if (field.type === "number") {
      const number = Number(String(raw).replace(",", "."));
      if (!Number.isNaN(number)) payload[field.name] = number;
      continue;
    }
    if (field.type === "checkbox") {
      payload[field.name] = Boolean(raw);
      continue;
    }
    if (field.type === "json") {
      payload[field.name] = JSON.parse(raw);
      continue;
    }
    if (field.type === "datetime") {
      payload[field.name] = new Date(raw).toISOString();
      continue;
    }
    if (field.type === "multi") {
      payload[field.name] = String(raw)
        .split(",")
        .map((part) => part.trim())
        .filter(Boolean);
      continue;
    }
    if (field.type === "multiselect") {
      payload[field.name] = [...raw];
      continue;
    }
    payload[field.name] = raw;
  }
  return payload;
}
