import { useState } from 'react'
import { Card } from '../../components/ui/Card'
import { DataTable, Pagination } from '../../components/ui/DataTable'
import { EmptyState } from '../../components/ui/EmptyState'
import type { Cell, Execution } from '../../types/api'

const SIZE = 20

function display(value: Cell | undefined) {
  if (value == null) return '—'
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

export function ResultsTable({ result }: { result: Execution }) {
  const [requestedPage, setPage] = useState(1)
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(result.row_count / SIZE)))
  return <Card className="results-card">
    <div className="card-title"><h2>Results</h2><span>{result.row_count} rows · {result.exec_ms} ms</span></div>
    {result.truncated && <p className="notice">Showing the first 200 rows. Narrow the query to see a smaller result.</p>}
    {result.rows.length ? <>
      <DataTable headings={result.columns} label="Query results">
        {result.rows.slice((page - 1) * SIZE, page * SIZE).map((row, index) => <tr key={index}>
          {result.columns.map(column => <td key={column}>{display(row[column])}</td>)}
        </tr>)}
      </DataTable>
      <Pagination page={page} size={SIZE} total={result.row_count} hasMore={page * SIZE < result.row_count} onPage={setPage} />
    </> : <EmptyState title="No rows matched" detail="The query ran successfully." />}
  </Card>
}
