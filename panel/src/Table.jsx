import React, { useMemo, useState } from "react";

const MONEY = /amount|owed|paid|balance|total|remaining|due|limit|cost|price|overdue/i;
const fmt = (v) => (typeof v === "number" ? v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : v);
const label = (k) => k.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

/** Sortable table. Money columns are right-aligned, formatted and show the currency in the header. */
export default function Table({ rows, currency, t }) {
  const [sort, setSort] = useState({ key: null, dir: 1 });
  const cols = rows.length ? Object.keys(rows[0]).filter((k) => k !== "draft_reminder") : [];
  const sorted = useMemo(() => {
    if (!sort.key) return rows;
    return [...rows].sort((a, b) => {
      const x = a[sort.key], y = b[sort.key];
      return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y))) * sort.dir;
    });
  }, [rows, sort]);
  if (!rows.length) return <p className="muted">{t.empty}</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{cols.map((k) => {
          const num = typeof rows[0][k] === "number";
          const money = num && MONEY.test(k);
          return (
            <th key={k} className={num ? "num" : ""} onClick={() => setSort({ key: k, dir: sort.key === k ? -sort.dir : 1 })}>
              {label(k)}{money && currency ? ` (${currency})` : ""}{sort.key === k ? (sort.dir > 0 ? " ▲" : " ▼") : ""}
            </th>);
        })}</tr></thead>
        <tbody>{sorted.map((r, i) => (
          <tr key={i}>{cols.map((k) => <td key={k} className={typeof r[k] === "number" ? "num" : ""}>{fmt(r[k])}</td>)}</tr>
        ))}</tbody>
      </table>
      <div className="muted small">{rows.length} {t.rows}</div>
    </div>
  );
}
