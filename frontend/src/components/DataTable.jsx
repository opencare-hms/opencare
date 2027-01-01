// SPDX-License-Identifier: AGPL-3.0-or-later
import { Spinner } from "./ui.jsx";
import { describeError } from "../lib/api.js";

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
    <div className="overflow-hidden rounded-b-xl bg-white">
      <div className="overflow-x-auto">
        <table className="min-w-full text-[13px]">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50">
              {columns.map((column) => (
                <th
                  key={column.key ?? column.label}
                  scope="col"
                  className={`whitespace-nowrap px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-500 ${
                    column.align === "right" ? "text-right" : ""
                  }`}
                >
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row, index) => (
              <tr
                key={rowKey(row, index)}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                className={`${
                  onRowClick ? "cursor-pointer hover:bg-slate-50" : ""
                } ${dense ? "text-xs" : ""}`}
              >
                {columns.map((column) => (
                  <td
                    key={column.key ?? column.label}
                    className={`px-4 align-top text-slate-700 ${
                      dense ? "py-2" : "py-3"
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
        <div className="border-t border-rose-100 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {describeError(error)}
        </div>
      ) : null}

      {!error && !rows.length ? (
        <div className="border-t border-slate-100 px-4 py-10 text-center">
          <p className="text-sm font-medium text-slate-700">{emptyTitle}</p>
          {emptyDescription ? (
            <p className="mt-1 text-xs text-slate-500">{emptyDescription}</p>
          ) : null}
        </div>
      ) : null}

      {loading ? (
        <div className="flex items-center gap-2 border-t border-slate-100 bg-slate-50 px-4 py-2 text-xs text-slate-500">
          <Spinner className="h-3.5 w-3.5" />
          Caricamento…
        </div>
      ) : null}

      {footer ? (
        <div className="border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
          {footer}
        </div>
      ) : null}
    </div>
  );
}
