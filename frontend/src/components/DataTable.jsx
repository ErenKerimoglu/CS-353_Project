// <DataTable
//   columns={[{ key: "pnr_code", label: "PNR" },
//             { key: "total_price", label: "Total", align: "right", render: r => formatTRY(r.total_price) }]}
//   rows={items} rowKey="booking_id" empty="No reservations yet"
//   onRowClick={r => navigate(`/bookings/${r.booking_id}`)} />
export default function DataTable({ columns, rows, rowKey, empty = "Nothing to show.", onRowClick = null }) {
  if (!rows || rows.length === 0) return <div className="empty">{empty}</div>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} style={{ textAlign: c.align ?? "left" }}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={rowKey ? r[rowKey] : i} onClick={onRowClick ? () => onRowClick(r) : undefined} className={onRowClick ? "clickable" : ""}>
              {columns.map((c) => (
                <td key={c.key} style={{ textAlign: c.align ?? "left" }}>{c.render ? c.render(r) : r[c.key]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
