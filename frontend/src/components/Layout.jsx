// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../lib/auth.jsx";
import { initials, humanize } from "../lib/format.js";
import {
  IconAmbulance,
  IconArchive,
  IconBaby,
  IconBed,
  IconCalendar,
  IconChart,
  IconClose,
  IconDashboard,
  IconDocument,
  IconFileText,
  IconFlask,
  IconHospital,
  IconLogout,
  IconMapPin,
  IconMenu,
  IconPill,
  IconScan,
  IconSearch,
  IconSettings,
  IconUser,
  IconUsers,
} from "./icons.jsx";

const GROUPS = [
  {
    label: "Area clinica",
    items: [
      { to: "/", label: "Dashboard", icon: IconDashboard, end: true },
      { to: "/pazienti", label: "Pazienti", icon: IconUsers },
      { to: "/ricoveri", label: "Ricoveri", icon: IconBed },
      { to: "/terapia-intensiva", label: "Terapia intensiva", icon: IconHospital },
      { to: "/pronto-soccorso", label: "Pronto soccorso", icon: IconAmbulance },
      { to: "/ambulatorio", label: "Ambulatorio", icon: IconCalendar },
      { to: "/laboratorio", label: "Laboratorio", icon: IconFlask },
      { to: "/radiologia", label: "Radiologia", icon: IconScan },
      { to: "/farmacia", label: "Farmacia", icon: IconPill },
      { to: "/materno-infantile", label: "Materno-infantile", icon: IconBaby },
      { to: "/sala-operatoria", label: "Blocco operatorio", icon: IconBed },
      { to: "/screening", label: "Screening oncologici", icon: IconSearch },
      { to: "/comunicazioni", label: "Comunicazioni", icon: IconDocument },
    ],
  },
  {
    label: "Documentazione",
    items: [
      { to: "/referti", label: "Referti", icon: IconFileText },
      { to: "/documenti", label: "Documenti", icon: IconDocument },
      { to: "/burocrazia", label: "Burocrazia", icon: IconArchive },
      { to: "/dove", label: "Dove è ora", icon: IconMapPin },
    ],
  },
  {
    label: "Direzione",
    items: [
      { to: "/statistiche", label: "Statistiche", icon: IconChart },
      { to: "/strutture", label: "Strutture", icon: IconHospital, setupOnly: true },
      { to: "/amministrazione", label: "Amministrazione", icon: IconSettings },
      { to: "/profilo", label: "Profilo", icon: IconUser },
    ],
  },
];

// Struttura di setup (SETUP01): solo amministrazione del sistema, niente aree cliniche.
const SETUP_GROUPS = [
  {
    label: "Amministrazione del sistema",
    items: [
      { to: "/strutture", label: "Strutture", icon: IconHospital },
      { to: "/amministrazione?tab=users", label: "Utenti", icon: IconUsers },
      { to: "/amministrazione?tab=roles", label: "Ruoli e permessi", icon: IconUser },
      { to: "/amministrazione?tab=structure", label: "Reparti e letti", icon: IconBed },
    ],
  },
  {
    label: "Sicurezza e configurazione",
    items: [
      { to: "/amministrazione?tab=audit", label: "Registro di audit", icon: IconDocument },
      { to: "/amministrazione?tab=system", label: "Sistema e backup", icon: IconSettings },
      { to: "/profilo", label: "Profilo", icon: IconUser },
    ],
  },
];

const ALL_ITEMS = [...GROUPS, ...SETUP_GROUPS].flatMap((group) => group.items);

function titleFor(pathname, search) {
  const current = `${pathname}${search}`;
  const match = [...ALL_ITEMS]
    .sort((a, b) => b.to.length - a.to.length)
    .find((item) => {
      const [base, query] = item.to.split("?");
      if (query) return current === item.to;
      return pathname === base || (base !== "/" && pathname.startsWith(`${base}/`));
    });
  return match?.label ?? "OpenCare";
}

export default function Layout() {
  const { user, signOut } = useAuth();
  const structureName = user?.structure?.name ?? "OpenCare";
  const structureCode = user?.structure?.code ?? "";
  const isSetup = structureCode === "SETUP01";
  const groups = isSetup
    ? SETUP_GROUPS
    : GROUPS.map((group) => ({
        ...group,
        items: group.items.filter((item) => !item.setupOnly || isSetup),
      }));
  const [open, setOpen] = useState(false);
  const [term, setTerm] = useState("");
  const [now, setNow] = useState(() => new Date());
  const location = useLocation();
  const navigate = useNavigate();
  const title = titleFor(location.pathname, location.search);
  const current = `${location.pathname}${location.search}`;

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 30000);
    return () => window.clearInterval(timer);
  }, []);

  function submitSearch(event) {
    event.preventDefault();
    const value = term.trim();
    navigate(value ? `/pazienti?q=${encodeURIComponent(value)}` : "/pazienti");
    setTerm("");
    setOpen(false);
  }

  return (
    <div className="flex min-h-screen bg-slate-100">
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col bg-slate-900 text-slate-200 transition-transform lg:static lg:w-60 lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between gap-2 border-b border-white/10 px-4">
          <Link to="/" className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal-600 text-white">
              <IconHospital className="h-5 w-5" />
            </span>
            <span className="min-w-0 leading-tight">
              <span className="block truncate text-sm font-semibold text-white">
                {structureName}
              </span>
              <span className="block truncate text-[11px] text-slate-400">
                {structureCode ? `Codice ${structureCode}` : "Gestionale ospedaliero"}
              </span>
            </span>
          </Link>
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="rounded-md p-1 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
            aria-label="Chiudi menu"
          >
            <IconClose className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4">
          {groups.map((group) => (
            <div key={group.label} className="mb-5">
              <p className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {group.label}
              </p>
              <div className="space-y-0.5">
                {group.items.map(({ to, label, icon: Icon, end }) => {
                  const [base, query] = to.split("?");
                  const isActive = query
                    ? current === to
                    : end
                      ? location.pathname === base
                      : location.pathname === base ||
                        location.pathname.startsWith(`${base}/`);
                  return (
                    <Link
                      key={to}
                      to={to}
                      onClick={() => setOpen(false)}
                      className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors ${
                        isActive
                          ? "bg-teal-600 text-white"
                          : "text-slate-300 hover:bg-white/5 hover:text-white"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span className="truncate">{label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-white/10 p-3">
          <div className="flex items-center gap-2.5 rounded-lg bg-white/5 px-2.5 py-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-600 text-xs font-semibold text-white">
              {initials(user?.full_name)}
            </span>
            <span className="min-w-0 leading-tight">
              <span className="block truncate text-xs font-medium text-white">
                {user?.full_name}
              </span>
              <span className="block truncate text-[11px] text-slate-400">
                {humanize(user?.professional_role)}
              </span>
            </span>
          </div>
          <button
            type="button"
            onClick={signOut}
            className="mt-2 flex w-full items-center justify-center gap-2 rounded-lg border border-white/10 px-2.5 py-2 text-xs font-medium text-slate-300 hover:bg-white/5 hover:text-white"
          >
            <IconLogout className="h-4 w-4" />
            Esci
          </button>
        </div>
      </aside>

      {open ? (
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          aria-label="Chiudi menu"
        />
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 flex-wrap items-center gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur lg:px-6">
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="btn px-2 lg:hidden"
            aria-label="Apri menu"
          >
            <IconMenu className="h-4 w-4" />
          </button>
          <h1 className="text-base font-semibold text-slate-900">{title}</h1>

          {!isSetup ? (
            <form onSubmit={submitSearch} className="relative ml-auto hidden md:block">
              <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={term}
                onChange={(event) => setTerm(event.target.value)}
                placeholder="Cerca paziente (cognome, nome, cartella)…"
                className="field-input w-72 pl-9"
              />
            </form>
          ) : null}

          <div className="ml-auto flex items-center gap-2 md:ml-2">
            <span className="hidden text-xs text-slate-500 sm:block">
              {user?.username}
            </span>
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-700 ring-1 ring-slate-200">
              {initials(user?.full_name)}
            </span>
          </div>
        </header>

        <main className="w-full flex-1 px-4 py-5 lg:px-6">
          {user?.must_change_password ? (
            <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <span className="font-semibold">Password temporanea.</span> Per motivi
              di sicurezza va cambiata prima dell'uso reale.{" "}
              <Link to="/profilo" className="font-semibold underline">
                Vai al profilo
              </Link>
              .
            </div>
          ) : null}
          <Outlet />
        </main>

        <footer className="flex flex-wrap items-center gap-3 border-t border-slate-200 bg-white px-4 py-2.5 text-[11px] text-slate-500 lg:px-6">
          <span className="flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
            Pronto
          </span>
          <span>
            Utente: <b className="font-medium text-slate-700">{user?.username}</b>
          </span>
          <span className="hidden sm:inline">
            Ruolo: {humanize(user?.professional_role)}
          </span>
          <span className="ml-auto tabular-nums">
            {now.toLocaleDateString("it-IT")}{" "}
            {now.toLocaleTimeString("it-IT", {
              hour: "2-digit",
              minute: "2-digit",
            })}
          </span>
        </footer>
      </div>
    </div>
  );
}
