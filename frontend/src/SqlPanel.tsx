import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { request } from './Workbench'

type Result = { columns: string[]; rows: unknown[][]; truncated: boolean; changed: boolean; total: number }

export function SqlPanel({ id, apiKey, onChanged }: { id: number; apiKey: string; onChanged: () => void }) {
  const [query, setQuery] = useState('SELECT * FROM data LIMIT 10')
  const run = useMutation<Result, Error>({
    mutationFn: () => request(`/api/datasets/${id}/sql`, {
      method: 'POST',
      headers: { 'X-Api-Key': apiKey, 'Content-Type': 'application/json' },
      body: JSON.stringify({ query }),
    }),
    onSuccess: result => { if (result.changed) onChanged() },
  })
  const result = run.data

  return (
    <section className="sql">
      <h2>SQL</h2>
      <p><small>SQLite syntax. This dataset is the table <code>data</code>. Changes are saved. Ctrl+Enter runs.</small></p>
      <textarea aria-label="SQL query" rows={5} spellCheck={false} value={query}
        onChange={e => setQuery(e.target.value)}
        onKeyDown={e => {
          if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !run.isPending) run.mutate()
        }} />
      <button disabled={!query.trim() || run.isPending} onClick={() => run.mutate()}>Run</button>
      {run.error && <p className="sql-error">{run.error.message}</p>}
      {result && (
        <>
          <p>
            {result.changed ? `Saved. ${result.total} rows.`
              : result.columns.length ? `${result.rows.length} rows${result.truncated ? ' (first 200)' : ''}` : 'No changes.'}
          </p>
          {result.columns.length > 0 && (
            <div className="table-scroll">
              <table>
                <thead><tr>{result.columns.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
                <tbody>
                  {result.rows.map((row, i) => (
                    <tr key={i}>{row.map((v, j) => <td key={j}>{v === null ? 'NULL' : String(v)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  )
}
