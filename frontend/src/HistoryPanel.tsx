import { useMutation, useQuery } from '@tanstack/react-query'
import { request } from './Workbench'

type Action = { id: number; kind: string; params: Record<string, unknown>; at: string }

function describe({ kind, params }: Action) {
  if (kind === 'drop') return `Dropped column ${params.column}`
  if (kind === 'filter') return `Kept rows where ${params.column} ${params.op} ${JSON.stringify(params.value)}`
  return `SQL: ${params.query}`
}

export function HistoryPanel({ id, version, apiKey, onChanged }: {
  id: number; version: number; apiKey: string; onChanged: () => void
}) {
  const { data, error } = useQuery<Action[]>({
    queryKey: ['history', id, version],
    queryFn: () => request(`/api/datasets/${id}/history`),
    staleTime: 0,
  })
  const revert = useMutation<unknown, Error, number>({
    mutationFn: action_id => request(`/api/datasets/${id}/revert`, {
      method: 'POST',
      headers: { 'X-Api-Key': apiKey, 'Content-Type': 'application/json' },
      body: JSON.stringify({ action_id }),
    }),
    onSuccess: onChanged,
  })

  function goBack(actionId: number) {
    if (window.confirm('Go back? Later steps will be permanently removed.')) revert.mutate(actionId)
  }

  return (
    <section className="history">
      <h2>History</h2>
      {error && <p className="sql-error">{error.message}</p>}
      {revert.error && <p className="sql-error">{revert.error.message}</p>}
      {data?.length === 0 && <p>No edits yet.</p>}
      {!!data?.length && (
        <>
          <ol>
            {data.map((a, i) => (
              <li key={a.id}>
                <code>{describe(a)}</code> <small>{new Date(a.at).toLocaleString()}</small>{' '}
                {i === data.length - 1 ? <small>(current)</small> : (
                  <button className="plain" disabled={revert.isPending} onClick={() => goBack(a.id)}>
                    Go back to here
                  </button>
                )}
              </li>
            ))}
          </ol>
          <button className="plain" disabled={revert.isPending} onClick={() => goBack(0)}>
            Reset to original
          </button>
        </>
      )}
    </section>
  )
}
