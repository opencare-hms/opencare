// SPDX-License-Identifier: AGPL-3.0-or-later
import { Spinner } from "./ui.jsx";
import { describeError } from "../lib/api.js";

/**
 * Tabella dati in stile griglia gestionale: intestazioni in rilievo, righe
 * alternate, selezione blu, stati di caricamento/errore/vuoto.
 */
export default function DataTable({
  columns,
  rows,
  rowKey = (row) => row.id,
  onRowClick,
  loading = false,
  error = null,
  emptyTitle = "Nessun dato",
  emptyDescription,
  footer,
  dense = false,
}) {
  return (
    <div className="overflow-hidden border border-[#b5b1a8] bg-white">
      <div className="overflow-x-auto">
        <table className="min-w-full text-[12px]">
          <thead>
            <tr className="bg-[#e4e1d7]">
              {columns.map((column, index) => (
                <th
                  key={column.key ?? column.label}
                  scope="col"
                  className={`whitespace-nowrap border-b border-r border-[#b5b1a8] px-2 py-1 text-left text-[11px] font-bold text-black ${
                    index === columns.length - 1 ? "border-r-0" : ""
                  } ${column.align === "right" ? "text-right" : ""}`}
                >
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr
                key={rowKey(row, index)}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                className={`${
                  index % 2 ? "bg-[#f7f6f1]" : "bg-white"
                } ${
                  onRowClick
                    ? "cursor-pointer hover:bg-[#dbe4f1]"
                    : ""
                } ${dense ? "text-[11px]" : ""}`}
              >
                {columns.map((column, columnIndex) => (
                  <td
                    key={column.key ?? column.label}
                    className={`border-b border-r border-[#e2ded4] px-2 ${
                      dense ? "py-[3px]" : "py-1"
                    } align-top text-black ${
                      columnIndex === columns.length - 1 ? "border-r-0" : ""
                    } ${column.align === "right" ? "text-right" : ""} ${
                      column.className ?? ""
                    }`}
                  >
                    {column.render
                      ? column.render(row)
                      : (row[column.key] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {error ? (
        <div className="border-t border-[#dedad0] bg-[#fdeeee] px-2 py-2 text-[11px] text-[#8a0f0f]">
          {describeError(error)}
        </div>
      ) : null}

      {!error && !rows.length ? (
        <div className="border-t border-[#dedad0] bg-white px-2 py-6 text-center">
          <p className="text-[12px] font-bold text-[#2a2926]">{emptyTitle}</p>
          {emptyDescription ? (
            <p className="mt-1 text-[11px] text-[#55534c]">{emptyDescription}</p>
          ) : null}
        </div>
      ) : null}

      {loading ? (
        <div className="flex items-center gap-2 border-t border-[#dedad0] bg-[#f7f6f1] px-2 py-1.5 text-[11px] text-[#2a2926]">
          <Spinner className="h-3.5 w-3.5" />
          Caricamento…
        </div>
      ) : null}

      {footer ? (
        <div className="border-t border-[#b5b1a8] bg-[#eceae2] px-2 py-1.5 text-[11px]">
          {footer}
        </div>
      ) : null}
    </div>
  );
}
