// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Alert, Badge, Button, Card, ErrorAlert } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { useAsync, useDebounced, useList } from "../lib/useList.js";

function userFields(roleOptions, departmentOptions) {
  return [
    { name: "username", label: "Nome utente", required: true },
    { name: "full_name", label: "Nome e cognome", required: true },
    {
      name: "professional_role",
      label: "Ruolo professionale",
      required: true,
      placeholder: "MEDICO, INFERMIERE, AMMINISTRATIVO…",
    },
    { name: "email", label: "Email", type: "email" },
    { name: "phone", label: "Telefono" },
    { name: "license_number", label: "Numero di iscrizione" },
    { name: "password", label: "Password iniziale", type: "password", hint: "Vuota = generata dal sistema." },
    {
      name: "role_codes",
      label: "Ruoli",
      type: "multiselect",
      options: roleOptions,
      hint: "Selezionare uno o più ruoli (Ctrl/Cmd).",
    },
    {
      name: "department_ids",
      label: "Reparti",
      type: "multiselect",
      options: departmentOptions,
      hint: "Solo per il personale di reparto.",
    },
  ];
}

const TAB_IDS = ["users", "roles", "audit", "structure", "system"];

export default function AdminPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedTab = searchParams.get("tab");
  const tab = TAB_IDS.includes(requestedTab) ? requestedTab : "users";
  function setTab(next) {
    const params = new URLSearchParams(searchParams);
    if (next === "users") {
      params.delete("tab");
    } else {
      params.set("tab", next);
    }
    setSearchParams(params, { replace: true });
  }
  const [userQuery, setUserQuery] = useState("");
  const [createUser, setCreateUser] = useState(false);
  const [rolesFor, setRolesFor] = useState(null);
  const [resetFor, setResetFor] = useState(null);
  const [resetResult, setResetResult] = useState(null);
  const [createRole, setCreateRole] = useState(false);
  const [permissionsFor, setPermissionsFor] = useState(null);
  const [createDept, setCreateDept] = useState(false);
  const [createRoom, setCreateRoom] = useState(false);
  const [createBed, setCreateBed] = useState(false);
  const [verify, setVerify] = useState(null);

  const query = useDebounced(userQuery.trim(), 300);
  const users = useList("/admin/users", { query, limit: 40, enabled: tab === "users" });
  const roles = useList("/admin/roles", { limit: 100, enabled: tab === "roles" || tab === "users" });
  const permissions = useList("/admin/permissions", { limit: 200, enabled: tab === "roles" });
  const audit = useList("/admin/audit-log", { limit: 40, enabled: tab === "audit" });
  const departments = useList("/admin/departments", { limit: 100, enabled: tab === "structure" || tab === "users" });
  const rooms = useList("/admin/rooms", { limit: 200, enabled: tab === "structure" });
  const beds = useList("/admin/beds", { limit: 200, enabled: tab === "structure" });
  const system = useAsync(() => (tab === "system" ? request("/admin/system/info") : Promise.resolve(null)), [tab]);
  const backups = useList("/admin/backups", { limit: 20, enabled: tab === "system" });

  const roleOptions = roles.items.map((role) => ({ value: role.code, label: role.code }));
  const departmentOptions = departments.items.map((dept) => ({
    value: dept.id,
    label: dept.name,
  }));

  return (
    <div>
      <PageHeader
        title="Amministrazione"
        description="Utenti, ruoli e permessi, registro di audit, struttura dei reparti e stato del sistema."
        actions={tab === "users" ? <Button onClick={() => setCreateUser(true)}>Nuovo utente</Button> : null}
      />

      <Tabs
        tabs={[
          { id: "users", label: "Utenti" },
          { id: "roles", label: "Ruoli e permessi" },
          { id: "audit", label: "Audit" },
          { id: "structure", label: "Struttura" },
          { id: "system", label: "Sistema" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "users" ? (
        <>
          {resetResult ? (
            <Alert tone="success" className="mb-4">
              Password temporanea per <span className="font-semibold">{resetResult.username}</span>:{" "}
              <span className="font-mono">{resetResult.temporary_password}</span>
            </Alert>
          ) : null}
          <Card>
            <div className="border-b border-slate-100 px-4 py-3">
              <input value={userQuery} onChange={(event) => setUserQuery(event.target.value)} className="field-input max-w-sm" placeholder="Cerca utente per nome o username" />
            </div>
            <DataTable
              columns={[
                { key: "username", label: "Utente", render: (row) => <span className="font-mono text-xs">{row.username}</span> },
                { key: "full_name", label: "Nome" },
                { key: "professional_role", label: "Ruolo", render: (row) => humanize(row.professional_role) },
                { key: "roles", label: "Ruoli", render: (row) => (row.roles ?? []).map((role) => (typeof role === "string" ? role : role.code)).join(", ") || "—" },
                { key: "active", label: "Stato", render: (row) => (row.active ? <Badge tone="success">Attivo</Badge> : <Badge tone="danger">Disattivato</Badge>) },
                { key: "last_login_at", label: "Ultimo accesso", render: (row) => (row.last_login_at ? formatDateTime(row.last_login_at) : "Mai") },
                {
                  key: "actions",
                  label: "",
                  align: "right",
                  render: (row) => (
                    <div className="flex justify-end gap-3">
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setRolesFor(row)}>Ruoli</button>
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setResetFor(row)}>Reset password</button>
                    </div>
                  ),
                },
              ]}
              rows={users.items}
              loading={users.loading}
              error={users.error}
              emptyTitle="Nessun utente"
            />
          </Card>
        </>
      ) : null}

      {tab === "roles" ? (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card className="xl:col-span-2">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Ruoli</h2>
              <Button onClick={() => setCreateRole(true)}>Nuovo ruolo</Button>
            </div>
            <DataTable
              columns={[
                { key: "code", label: "Codice", render: (row) => <span className="font-mono text-xs">{row.code}</span> },
                { key: "name_key", label: "Nome", render: (row) => humanize(row.name_key) },
                { key: "is_system", label: "Di sistema", render: (row) => (row.is_system ? "Sì" : "No") },
                { key: "permissions", label: "Permessi", render: (row) => (row.permissions ?? []).length },
                {
                  key: "edit",
                  label: "",
                  align: "right",
                  render: (row) => (
                    <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setPermissionsFor(row)}>
                      Modifica permessi
                    </button>
                  ),
                },
              ]}
              rows={roles.items}
              loading={roles.loading}
              error={roles.error}
              emptyTitle="Nessun ruolo"
            />
          </Card>
          <Card className="p-4">
            <h2 className="text-sm font-semibold text-slate-900">Catalogo permessi</h2>
            <p className="mt-1 text-xs text-slate-500">{(permissions.items ?? []).length} permessi disponibili</p>
            <div className="mt-3 max-h-96 space-y-1 overflow-y-auto text-xs">
              {permissions.items.map((permission) => (
                <div key={permission.code} className="flex justify-between border-b border-slate-100 py-1">
                  <span className="font-mono text-slate-700">{permission.code}</span>
                  <span className="text-slate-400">{permission.module}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      ) : null}

      {tab === "audit" ? (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Registro di audit</h2>
            <Button variant="secondary" onClick={async () => setVerify(await request("/admin/audit/verify"))}>
              Verifica catena
            </Button>
          </div>
          {verify ? (
            <div className="px-4 pt-3">
              <Alert tone={verify.ok ? "success" : "error"}>
                {verify.ok ? "Catena di audit integra" : "Catena di audit non integra"} · {verify.checked} record verificati
              </Alert>
            </div>
          ) : null}
          <DataTable
            columns={[
              { key: "occurred_at", label: "Quando", render: (row) => formatDateTime(row.occurred_at) },
              { key: "actor_id", label: "Attore" },
              { key: "action", label: "Azione" },
              { key: "entity", label: "Entità" },
              { key: "entity_id", label: "ID" },
              { key: "patient_id", label: "Paziente" },
              { key: "request_id", label: "Richiesta" },
            ]}
            rows={audit.items}
            loading={audit.loading}
            error={audit.error}
            emptyTitle="Nessuna voce di audit"
          />
        </Card>
      ) : null}

      {tab === "structure" ? (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Reparti</h2>
              <Button onClick={() => setCreateDept(true)}>Nuovo</Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "code", label: "Codice" },
                { key: "name", label: "Nome" },
                { key: "kind", label: "Tipo", render: (row) => row.kind ?? "—" },
              ]}
              rows={departments.items}
              loading={departments.loading}
              emptyTitle="Nessun reparto"
            />
          </Card>
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Stanze</h2>
              <Button onClick={() => setCreateRoom(true)}>Nuova</Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "code", label: "Codice" },
                { key: "name", label: "Nome" },
                { key: "capacity", label: "Posti" },
              ]}
              rows={rooms.items}
              loading={rooms.loading}
              emptyTitle="Nessuna stanza"
            />
          </Card>
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Letti</h2>
              <Button onClick={() => setCreateBed(true)}>Nuovo</Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "code", label: "Codice" },
                { key: "status", label: "Stato", render: (row) => humanize(row.status) },
                { key: "isolation_capable", label: "Isolamento", render: (row) => (row.isolation_capable ? "Sì" : "No") },
              ]}
              rows={beds.items}
              loading={beds.loading}
              emptyTitle="Nessun letto"
            />
          </Card>
        </div>
      ) : null}

      {tab === "system" ? (
        <div className="grid gap-4 xl:grid-cols-2">
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">Informazioni di sistema</h2>
            {system.loading ? <p className="mt-2 text-sm text-slate-500">Caricamento…</p> : null}
            {system.error ? <div className="mt-2"><ErrorAlert error={system.error} /></div> : null}
            <dl className="mt-3 grid gap-2 sm:grid-cols-2">
              {Object.entries(system.data ?? {}).map(([key, value]) => (
                <div key={key}>
                  <dt className="text-[11px] uppercase tracking-wide text-slate-500">{humanize(key)}</dt>
                  <dd className="text-sm text-slate-800">
                    {value === null || value === undefined
                      ? "—"
                      : typeof value === "object"
                        ? JSON.stringify(value)
                        : String(value)}
                  </dd>
                </div>
              ))}
            </dl>
          </Card>
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Backup cifrati</h2>
              <Button onClick={async () => { await api.post("/admin/backup", {}); backups.reload(); }}>Crea backup</Button>
            </div>
            <DataTable
              columns={[
                { key: "id", label: "ID", render: (row) => <span className="font-mono text-xs">{row.id?.slice(0, 8)}</span> },
                { key: "created_at", label: "Creato", render: (row) => formatDateTime(row.created_at ?? row.generated_at) },
                { key: "size_bytes", label: "Dimensione", render: (row) => (row.size_bytes ? `${Math.round(row.size_bytes / 1024)} kB` : "—") },
              ]}
              rows={backups.items}
              loading={backups.loading}
              error={backups.error}
              emptyTitle="Nessun backup"
            />
            <p className="px-4 py-3 text-xs text-slate-500">
              Il ripristino si esegue da riga di comando a servizio fermo: l'API lo rifiuta di proposito.
            </p>
          </Card>
        </div>
      ) : null}

      <ActionDialog
        open={createUser}
        title="Nuovo utente"
        fields={userFields(roleOptions, departmentOptions)}
        submitLabel="Crea utente"
        size="lg"
        onClose={() => setCreateUser(false)}
        onSubmit={async (payload) => {
          await api.post("/admin/users", payload);
          users.reload();
        }}
      />

      <ActionDialog
        open={Boolean(rolesFor)}
        title={`Ruoli di ${rolesFor?.username ?? ""}`}
        fields={[
          {
            name: "role_codes",
            label: "Ruoli",
            type: "multiselect",
            required: true,
            options: roleOptions,
            defaultValue: (rolesFor?.roles ?? []).map((role) =>
              typeof role === "string" ? role : role.code,
            ),
          },
        ]}
        submitLabel="Salva ruoli"
        onClose={() => setRolesFor(null)}
        onSubmit={async (payload) => {
          await api.put(`/admin/users/${rolesFor.id}/roles`, payload);
          users.reload();
        }}
      />

      <ActionDialog
        open={Boolean(resetFor)}
        title={`Reimposta password di ${resetFor?.username ?? ""}`}
        fields={[]}
        submitLabel="Reimposta password"
        onClose={() => setResetFor(null)}
        onSubmit={async () => {
          const result = await request(`/admin/users/${resetFor.id}/reset-password`, { method: "POST" });
          setResetResult({ username: resetFor.username, temporary_password: result.temporary_password });
          users.reload();
        }}
      />

      <ActionDialog
        open={createRole}
        title="Nuovo ruolo"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name_key", label: "Nome" },
          { name: "description_key", label: "Descrizione" },
        ]}
        submitLabel="Crea ruolo"
        onClose={() => setCreateRole(false)}
        onSubmit={async (payload) => {
          await api.post("/admin/roles", payload);
          roles.reload();
        }}
      />

      <ActionDialog
        open={Boolean(permissionsFor)}
        title={`Permessi del ruolo ${permissionsFor?.code ?? ""}`}
        description="Inserisci i codici permesso separati da virgola: la sostituzione è atomica."
        fields={[
          {
            name: "permissions",
            label: "Codici permesso",
            type: "multi",
            required: true,
            full: true,
            defaultValue: (permissionsFor?.permissions ?? []).map((permission) => (typeof permission === "string" ? permission : permission.code)).join(","),
            hint: `Catalogo: ${(permissions.items ?? []).map((permission) => permission.code).join(", ").slice(0, 300)}…`,
          },
        ]}
        submitLabel="Salva permessi"
        size="lg"
        onClose={() => setPermissionsFor(null)}
        onSubmit={async (payload) => {
          await api.put(`/admin/roles/${permissionsFor.id}/permissions`, payload);
          roles.reload();
        }}
      />

      <ActionDialog
        open={createDept}
        title="Nuovo reparto"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name", label: "Nome", required: true },
          { name: "kind", label: "Tipo", placeholder: "WARD, ER, OBI…" },
          { name: "beds_count", label: "Letti", type: "number" },
          { name: "is_er", label: "Pronto soccorso", type: "checkbox", checkboxLabel: "Reparto di PS" },
          { name: "is_operating_theatre", label: "Sala operatoria", type: "checkbox", checkboxLabel: "Blocco operatorio" },
          { name: "active", label: "Attivo", type: "checkbox", defaultValue: true, checkboxLabel: "Reparto attivo" },
        ]}
        submitLabel="Crea reparto"
        onClose={() => setCreateDept(false)}
        onSubmit={async (payload) => {
          await api.post("/admin/departments", payload);
          departments.reload();
        }}
      />

      <ActionDialog
        open={createRoom}
        title="Nuova stanza"
        fields={[
          { name: "department_id", label: "Reparto", type: "select", required: true, options: departments.items.map((dept) => ({ value: dept.id, label: dept.name })) },
          { name: "code", label: "Codice", required: true },
          { name: "name", label: "Nome", required: true },
          { name: "kind", label: "Tipo", placeholder: "WARD, BOX, ISOLATION…" },
          { name: "capacity", label: "Posti letto", type: "number" },
          { name: "active", label: "Attiva", type: "checkbox", defaultValue: true, checkboxLabel: "Stanza attiva" },
        ]}
        submitLabel="Crea stanza"
        onClose={() => setCreateRoom(false)}
        onSubmit={async (payload) => {
          await api.post("/admin/rooms", payload);
          rooms.reload();
        }}
      />

      <ActionDialog
        open={createBed}
        title="Nuovo letto"
        fields={[
          { name: "room_id", label: "Stanza", type: "select", required: true, options: rooms.items.map((room) => ({ value: room.id, label: `${room.code} · ${room.name}` })) },
          { name: "code", label: "Codice letto", required: true },
          { name: "isolation_capable", label: "Isolamento", type: "checkbox", checkboxLabel: "Adatto all'isolamento" },
        ]}
        submitLabel="Crea letto"
        onClose={() => setCreateBed(false)}
        onSubmit={async (payload) => {
          await api.post("/admin/beds", payload);
          beds.reload();
        }}
      />
    </div>
  );
}
