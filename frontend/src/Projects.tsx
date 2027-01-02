import { useState, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { request } from './Workbench'

// eslint-disable-next-line react-refresh/only-export-components
export function useApiKey() {
  const [apiKey, setApiKey] = useState(() => sessionStorage.getItem('apiKey') ?? '')
  function update(value: string) {
    setApiKey(value)
    sessionStorage.setItem('apiKey', value)
  }
  return [apiKey, update] as const
}

export function ApiKeyInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <input aria-label="API key" type="password" placeholder="API key"
      value={value} onChange={e => onChange(e.target.value)} />
  )
}

type Project = { id: number; name: string; datasets: number }

export function Projects() {
  const [apiKey, setApiKey] = useApiKey()
  const [name, setName] = useState('')
  const navigate = useNavigate()
  const { data, error, isPending } = useQuery<Project[]>({
    queryKey: ['projects'],
    queryFn: () => request('/api/projects'),
    staleTime: 0,
  })
  const create = useMutation({
    mutationFn: () => request('/api/projects', {
      method: 'POST',
      headers: { 'X-Api-Key': apiKey, 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    }),
    onSuccess: project => navigate(`/projects/${project.id}`),
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    if (name.trim()) create.mutate()
  }

  return (
    <div className="projects">
      <header>
        <h1>Dataset Builder</h1>
        <ApiKeyInput value={apiKey} onChange={setApiKey} />
      </header>
      <section>
        <h2>Projects</h2>
        <form onSubmit={submit}>
          <input aria-label="Project name" placeholder="New project name" maxLength={100}
            value={name} onChange={e => setName(e.target.value)} />
          <button type="submit" disabled={!name.trim() || create.isPending}>Create project</button>
        </form>
        {create.error && <p>{create.error.message}</p>}
        {isPending && <p>Loading…</p>}
        {error && <p>{error.message}</p>}
        <ul>
          {data?.map(p => (
            <li key={p.id}>
              <Link to={`/projects/${p.id}`}>{p.name}</Link>
              <small> {p.datasets} {p.datasets === 1 ? 'dataset' : 'datasets'}</small>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
