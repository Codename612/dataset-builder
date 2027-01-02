import {useState} from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'

export async function request(url:string, init?:RequestInit) {
    const res = await fetch(url, init)
    const body = await res.json().catch(() => null)
    if (!res.ok) throw new Error(body?.detail ?? `Request failed (${res.status})`)
        return body     
}

export function ImportButton({ source, name, url, projectId, apiKey, onImported }: { source: string; name: string; url: string; projectId: number; apiKey: string; onImported: (id: number) => void }) {
  const m = useMutation({
    mutationFn: () => request(source === 'huggingface'
      ? `/api/import?${new URLSearchParams({ name, project_id: String(projectId) })}`
      : `/api/import-file?${new URLSearchParams({ url, project_id: String(projectId) })}`,
      { method: 'POST', headers: { 'X-Api-Key': apiKey } }),
    onSuccess: data => onImported(data.dataset_id),
  })
  return (
    <>
      <button onClick={() => m.mutate()} disabled={m.isPending}>
        {m.isPending ? 'Importing…' : 'Import'}
      </button>
      {m.error && <p>{m.error.message}</p>}
    </>
  )
}

export function DataTable({ id, dropping = [] }: { id: number; dropping?: string[] }) {
  const [offset, setOffset] = useState(0)
  const { data, error } = useQuery({
    queryKey: ['preview', id, offset],
    queryFn: () => request(`/api/preview?dataset_id=${id}&limit=20&offset=${offset}`),
  })
  const rows: Record<string, unknown>[] = data?.rows ?? []
  const columns = Object.keys(rows[0] ?? {})
  const total: number = data?.total ?? 0

  return (
    <section className="table-block">
      {error && <p>{error.message}</p>}
      <p>
        <a href={`/api/download?dataset_id=${id}&format=csv`} download>Download CSV</a>{' '}
        <a href={`/api/download?dataset_id=${id}&format=json`} download>Download JSON</a>
      </p>
      {data && (
        <p>Rows {offset + 1}–{offset + rows.length} of {total.toLocaleString()}</p>
      )}
      <div className="table-scroll">
        <table>
          <thead><tr>{columns.map(c => <th key={c} className={dropping.includes(c) ? 'dropping' : ''}>{c}</th>)}</tr></thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>{columns.map(c => (
                <td key={c} className={dropping.includes(c) ? 'dropping' : ''}>{typeof row[c] === 'string' 
                  ? (row[c] as string).slice(0, 200)
                  : JSON.stringify(row[c])}</td>
              ))}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <button disabled={offset === 0} onClick={() => setOffset(offset - 20)}>Previous</button>{' '}
      <button disabled={offset + rows.length >= total} onClick={() => setOffset(offset + 20)}>Next</button>
    </section>
  )
}