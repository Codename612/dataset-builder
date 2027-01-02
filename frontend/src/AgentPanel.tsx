import { useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { request } from './Workbench'

type Action = { tool: string; args: { column: string; op?: string; value?: unknown } }
type Plan = { message: string; actions: Action[] }

const describe = ({ tool, args }: Action) =>
  tool === 'drop_column'
    ? `Drop column "${args.column}"`
    : `Keep only rows where "${args.column}" ${args.op} ${JSON.stringify(args.value)}`

export function AgentPanel({ id, apiKey, onDropping, onChanged }: {
  id: number; apiKey: string
  onDropping: (columns: string[]) => void; onChanged: () => void
}) {
  const [prompt, setPrompt] = useState('')

  const post = (path: string, body: object) =>
    request(`/api/agent/${path}`, {
      method: 'POST',
      headers: { 'X-Api-Key': apiKey, 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_id: id, ...body }),
    })

  const plan = useMutation({
    mutationFn: (): Promise<Plan> => post('plan', { prompt }),
    onSuccess: p => onDropping(
      p.actions.filter(a => a.tool === 'drop_column').map(a => a.args.column)),
  })

  const apply = useMutation({
    mutationFn: (actions: Action[]) => post('apply', { actions }),
    onSuccess: () => { plan.reset(); onDropping([]); onChanged() },
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    apply.reset()
    onDropping([])
    plan.mutate()
  }

  const failed = apply.data?.results.find((r: { error?: string }) => r.error)

  return (
    <div className="panel">
      <h2>Agent</h2>
      <form onSubmit={submit}>
        <input value={prompt} onChange={e => setPrompt(e.target.value)}
          placeholder="Ask for a change…" />
        <button disabled={!prompt.trim() || plan.isPending || apply.isPending}>
          {plan.isPending ? 'Thinking…' : 'Ask'}
        </button>
      </form>

      {plan.data && (
        <>
          <p>{plan.data.message}</p>
          {plan.data.actions.length > 0 && (
            <>
              <ul>{plan.data.actions.map((a, i) => <li key={i}>{describe(a)}</li>)}</ul>
              <button className="delete" disabled={apply.isPending}
                onClick={() => apply.mutate(plan.data.actions)}>Apply</button>{' '}
              <button className="plain" disabled={apply.isPending}
                onClick={() => { plan.reset(); onDropping([]) }}>Discard</button>
            </>
          )}
        </>
      )}
      {(plan.error || apply.error) && <p>{(plan.error || apply.error)?.message}</p>}
      {failed && <p>Stopped: {failed.error}</p>}
    </div>
  )
}