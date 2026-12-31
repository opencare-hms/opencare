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
      { to: "/pronto-soccorso", label: "Pronto soccorso", icon: IconAmbulance },
      { to: "/ambulatorio", label: "Ambulatorio", icon: IconCalendar },
      { to: "/laboratorio", label: "Laboratorio", icon: IconFlask },
      { to: "/radiologia", label: "Radiologia", icon: IconScan },
      { to: "/farmacia", label: "Farmacia", icon: IconPill },
      { to: "/materno-infantile", label: "Materno-infantile", icon: IconBaby },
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

function WindowButtons() {
  return (
    <div className="flex items-center gap-[3px]" aria-hidden="true">
      <span className="win-button">_</span>
      <span className="win-button">□</span>
      <span className="win-button bg-[#c0392b] text-white">×</span>
    </div>
  );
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
    <div className="flex min-h-screen flex-col bg-[#d4d0c8]">
      <div className="retro-titlebar flex h-[26px] shrink-0 items-center justify-between gap-2 px-1.5">
        <div className="flex min-w-0 items-center gap-2">
          <span className="flex h-[18px] w-[18px] items-center justify-center border border-[#7fa0cc] bg-[#dbe4f1] text-[#0a246a]">
            <IconHospital className="h-3.5 w-3.5" />
          </span>
          <span className="truncate text-[12px] font-bold">
            {structureName} — Gestionale ospedaliero
          </span>
          <span className="hidden truncate text-[11px] text-white/80 sm:inline">
            [{title}]
          </span>
        </div>
        <WindowButtons />
      </div>

      <div className="flex flex-1 items-stretch">
        <aside
          className={`fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col border-r border-[#808080] bg-[#ece9d8] shadow-[2px_0_0_rgba(0,0,0,0.2)] transition-transform lg:static lg:w-56 lg:translate-x-0 ${
            open ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          <div className="flex items-center justify-between gap-2 border-b border-[#b5b1a8] bg-[#d4d0c8] px-1.5 py-1">
            <Link to="/" className="flex min-w-0 items-center gap-1.5">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center border border-[#808080] bg-[#dbe4f1] text-[#0a246a] shadow-[inset_1px_1px_0_#fff]">
                <IconHospital className="h-4 w-4" />
              </span>
              <span className="min-w-0 leading-tight">
                <span className="block truncate text-[12px] font-bold text-black">
                  {structureName}
                </span>
                <span className="block truncate font-mono text-[10px] text-[#3b3a35]">
                  {structureCode ? `Codice ${structureCode}` : "versione 2.0"}
                </span>
              </span>
            </Link>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="win-button lg:hidden"
              aria-label="Chiudi menu"
            >
              ×
            </button>
          </div>

          <nav className="flex-1 overflow-y-auto p-1.5">
            {groups.map((group) => (
              <div key={group.label} className="retro-group mb-2">
                <p className="border-b border-[#b5b1a8] bg-[#e4e1d7] px-1.5 py-1 text-[10px] font-bold uppercase tracking-wide text-[#2a2926]">
                  {group.label}
                </p>
                <div className="p-[2px]">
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
                        className={`flex items-center gap-1.5 px-1.5 py-[3px] text-[12px] leading-tight ${
                          isActive
                            ? "bg-[#316ac5] font-bold text-white"
                            : "text-black hover:bg-[#dbe4f1]"
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{label}</span>
                      </Link>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>

          <div className="border-t border-[#b5b1a8] bg-[#ece9d8] p-1.5">
            <div className="retro-inset flex items-center gap-2 px-1.5 py-1">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center border border-[#808080] bg-[#d4d0c8] text-[10px] font-bold text-black">
                {initials(user?.full_name)}
              </span>
              <span className="min-w-0 leading-tight">
                <span className="block truncate text-[11px] font-bold text-black">
                  {user?.full_name}
                </span>
                <span className="block truncate text-[10px] text-[#3b3a35]">
                  {humanize(user?.professional_role)}
                </span>
              </span>
            </div>
            <button
              type="button"
              onClick={signOut}
              className="mt-1.5 flex w-full items-center gap-1.5 border border-[#b5b1a8] bg-[#e4e1d7] px-1.5 py-[3px] text-[11px] text-[#0a246a] hover:bg-[#dbe4f1]"
            >
              <IconLogout className="h-3.5 w-3.5" />
              Esci
            </button>
          </div>
        </aside>

        {open ? (
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-30 bg-black/40 lg:hidden"
            aria-label="Chiudi menu"
          />
        ) : null}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="retro-toolbar sticky top-0 z-20 flex flex-wrap items-center gap-1.5 px-1.5 py-1">
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="btn px-1.5 py-0 lg:hidden"
              aria-label="Apri menu"
            >
              <IconMenu className="h-4 w-4" />
            </button>
            <h1 className="border border-[#a0a0a0] bg-white px-2 py-[1px] text-[12px] font-bold text-black shadow-[inset_1px_1px_0_rgba(0,0,0,0.12)]">
              {title}
            </h1>

            {!isSetup ? (
              <form onSubmit={submitSearch} className="relative ml-auto hidden md:block">
                <IconSearch className="pointer-events-none absolute left-1.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#55534c]" />
                <input
                  type="search"
                  value={term}
                  onChange={(event) => setTerm(event.target.value)}
                  placeholder="Cerca paziente (cognome, nome, cartella)…"
                  className="field-input w-64 py-0 pl-6 pr-2"
                />
              </form>
            ) : null}

            <div className="ml-auto flex items-center gap-1.5 md:ml-1">
              <span className="hidden text-[11px] text-[#2a2926] sm:block">
                {user?.username}
              </span>
              <span className="flex h-6 w-6 items-center justify-center border border-[#808080] bg-[#d4d0c8] text-[10px] font-bold text-black">
                {initials(user?.full_name)}
              </span>
            </div>
          </header>

          <main className="w-full flex-1 px-2 py-2 lg:px-3">
            {user?.must_change_password ? (
              <div className="mb-2 border border-[#a86f00] bg-[#fff8e1] px-2 py-1.5 text-[11px] text-[#4a2f00]">
                <span className="font-bold">Password temporanea.</span> Per motivi
                di sicurezza va cambiata prima dell'uso reale.{" "}
                <Link to="/profilo" className="font-bold underline">
                  Vai al profilo
                </Link>
                .
              </div>
            ) : null}
            <Outlet />
          </main>

        </div>
      </div>

      <footer className="retro-statusbar sticky bottom-0 z-30 flex flex-wrap items-center gap-2 px-2 py-[3px] text-[10px] text-[#2a2926]">
        <span className="border border-[#a0a0a0] bg-[#f1efe2] px-1.5 py-[1px]">
          Pronto
        </span>
        <span>
          Utente: <b>{user?.username}</b>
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
  );
}
