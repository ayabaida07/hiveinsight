import React from 'react'

// Tabular preview of the rows returned by the query.
export default function ResultsTable({ profile }) {
  const { columns, rows, truncated } = profile
  if (!columns || columns.length === 0) {
    return null
  }
  return (
    <div className="card card-pad reveal d4">
      <p className="section-label">Results preview</p>
      <p className="section-note">{profile.row_count} row(s) returned</p>
      <div className="tablewrap">
        <table className="res">
          <thead>
            <tr>{columns.map((c, i) => <th key={i}>{c}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                {r.map((cell, j) => (
                  <td key={j}>{cell === null ? '∅' : String(cell)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {truncated && (
        <p className="res-note">
          Display limited to the first rows for the preview.
        </p>
      )}
    </div>
  )
}
