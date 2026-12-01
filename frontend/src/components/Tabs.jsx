// SPDX-License-Identifier: AGPL-3.0-or-later

/** Schede in stile "notebook" di Windows: linguette in rilievo unite al pannello. */
export default function Tabs({ tabs, value, onChange }) {
  return (
    <div className="mb-2 flex flex-wrap items-end gap-[2px] border-b-2 border-[#8c8c8c] pl-1">
      {tabs.map((tab) => {
        const active = tab.id === value;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={`-mb-[2px] flex items-center gap-1.5 border border-[#8c8c8c] border-b-0 px-2 py-[3px] text-[11px] ${
              active
                ? "translate-y-[1px] bg-[#fbfaf7] font-bold text-black shadow-[inset_1px_1px_0_#fff]"
                : "bg-[#e4e1d7] text-[#2a2926] hover:bg-[#ece9d8]"
            }`}
          >
            {tab.label}
            {tab.count !== undefined ? (
              <span
                className={`border px-1 text-[10px] font-bold tabular-nums ${
                  active
                    ? "border-[#1c4d96] bg-[#dbe4f1] text-[#0a246a]"
                    : "border-[#a0a0a0] bg-[#f7f6f1] text-[#2a2926]"
                }`}
              >
                {tab.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
