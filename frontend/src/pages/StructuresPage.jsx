// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { Navigate } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import PageHeader from "../components/PageHeader.jsx";
import { Alert, Badge, Button, Card } from "../components/ui.jsx";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { useList } from "../lib/useList.js";

export default function StructuresPage() {
  const { user } = useAuth();
  const structures = useList("/admin/structures", { limit: 100 });
  const [create, setCreate] = useState(false);
  const [created, setCreated] = useState(null);

  if (user?.structure?.code !== "SETUP01") {
    return <Navigate to="/" replace />;
  }

  return (
    <div>
      <PageHeader
        title="Strutture"
        description="Elenco delle strutture collegate. Da Admin Setup si crea una nuova struttura insieme al primo account di setup e al suo codice di accesso."
        actions={<Button onClick={() => setCreate(true)}>Nuova struttura</Button>}
      />

      {created ? (
        <Alert tone="success" className="mb-4">
          <p>
            Struttura <b>{created.structure.name}</b> creata con codice{" "}
            <span className="font-mono font-bold">{created.structure.code}</span>.
          </p>
          <p className="mt-1">
            Primo account:{" "}
            <span className="font-mono font-bold">{created.admin_username}</span> —
            password temporanea:{" "}
            <span className="font-mono font-bold">{created.temporary_password}</span>
          </p>
          <p className="mt-1 text-[10px]">
            La password è mostrata una sola volta: consegnarla all'amministratore
            della struttura. Al primo accesso sarà richiesto il cambio.
          </p>
        </Alert>
      ) : null}

      <Card>
        <DataTable
          columns={[
            {
              key: "code",
              label: "Codice",
              render: (row) => (
                <span className="font-mono font-semibold">{row.code}</span>
              ),
            },
            {
              key: "name",
              label: "Struttura",
              render: (row) => (
                <span className="flex items-center gap-2">
                  {row.name}
                  {row.code === "SETUP01" ? (
                    <Badge tone="teal">Setup</Badge>
                  ) : null}
                  {row.id === user?.structure?.id ? (
                    <Badge tone="success">Corrente</Badge>
                  ) : null}
                </span>
              ),
            },
            { key: "users_count", label: "Utenti", align: "right" },
          ]}
          rows={structures.items}
          loading={structures.loading}
          error={structures.error}
          emptyTitle="Nessuna struttura"
          emptyDescription="Creare la prima struttura con il pulsante «Nuova struttura»."
        />
      </Card>

      <ActionDialog
        open={create}
        title="Nuova struttura"
        description="Vengono creati la struttura, il codice di accesso e il primo account amministratore."
        fields={[
          {
            name: "code",
            label: "Codice struttura",
            required: true,
            placeholder: "es. OSP01",
            hint: "Lettere, numeri, trattino o underscore (2-16 caratteri).",
          },
          {
            name: "name",
            label: "Nome struttura",
            required: true,
            placeholder: "es. Ospedale Civile",
          },
          {
            name: "admin_username",
            label: "Nome utente del primo account",
            required: true,
            placeholder: "es. admin",
          },
          {
            name: "admin_full_name",
            label: "Nome e cognome",
            required: true,
            placeholder: "es. Amministratore Struttura",
          },
          {
            name: "password",
            label: "Password iniziale",
            type: "password",
            hint: "Vuota = generata dal sistema e mostrata una sola volta.",
          },
        ]}
        submitLabel="Crea struttura"
        size="lg"
        onClose={() => setCreate(false)}
        onSubmit={async (payload) => {
          const result = await api.post("/admin/structures", payload);
          setCreated(result);
          structures.reload();
        }}
      />
    </div>
  );
}
