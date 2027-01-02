import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { request } from './Workbench'

type Column = { name: string; types: string[] }

export function EditPanel({ id, apiKey, onChanged }: {
  id: number; apiKey: string; onChanged: () => void
}) {
  const [column, setColumn] = useState('')
  const [op, setOp] = useState('eq')
  const [value, setValue] = useState('')

  const { data } = useQuery({
    queryKey: ['columns', id],
    queryFn: () => request(`/api/columns?dataset_id=${id}`),
  })
  const columns: Column[] = data?.columns ?? []
  const selected = columns.find(c => c.name === column)

  function typedValue() {
    if (op === 'contains') return value
    if (selected?.types.includes('number')) return Number(value)
    if (selected?.types.includes('boolean')) return value === 'true'
    return value
  }

  const edit = useMutation({
    mutationFn: (kind: 'drop' | 'filter') =>
      kind === 'drop'
        ? request(`/api/drop-column?${new URLSearchParams({ dataset_id: String(id), column })}`,
            { method: 'POST', headers: { 'X-Api-Key': apiKey } })
        : request('/api/filter', {
            method: 'POST',
            headers: { 'X-Api-Key': apiKey, 'Content-Type': 'application/json' },
            body: JSON.stringify({ dataset_id: id, column, op, value: typedValue() }),
          }),
    onSuccess: (_, kind) => {
      if (kind === 'drop') setColumn('')
      onChanged()
    },
  })

  const run = (kind: 'drop' | 'filter', question: string) => {
    if (window.confirm(question)) edit.mutate(kind)
  }

  return (
    <div className="panel">
      <h2>Edit</h2>
      <select aria-label="Column" value={column} onChange={e => setColumn(e.target.value)}>
        <option value="">Choose a column</option>
        {columns.map(c => <option key={c.name}>{c.name}</option>)}
      </select>
      <button className="delete" disabled={!selected || edit.isPending}
        onClick={() => run('drop', `Drop column "${column}"?`)}>Drop column</button>

      <select aria-label="Condition" value={op} onChange={e => setOp(e.target.value)}>
        <option value="eq">equals</option>
        <option value="ne">does not equal</option>
        <option value="gt">greater than</option>
        <option value="lt">less than</option>
        <option value="contains">contains</option>
      </select>
      <input value={value} onChange={e => setValue(e.target.value)} placeholder="Value" />
      <button className="delete" disabled={!selected || value === '' || edit.isPending}
        onClick={() => run('filter', 'Keep matching rows and delete the rest?')}>Filter</button>
      {edit.error && <p>{edit.error.message}</p>}
    </div>
  )
}