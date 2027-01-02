import { useState, type FormEvent } from 'react'
import { useQuery, useQueryClient, keepPreviousData } from '@tanstack/react-query'
import { Link, NavLink, useNavigate, useParams } from 'react-router'
import { request } from './Workbench'
import { SqlPanel } from './SqlPanel'
import { HistoryPanel } from './HistoryPanel'
import { useApiKey, ApiKeyInput } from './Projects'
import { ImportButton, DataTable } from './Workbench'
import { EditPanel } from './EditPanel'
import { AgentPanel } from './AgentPanel'

type Dataset = {
  source: string
  name: string
  url: string
  description: string
}

type SearchResponse = {
  results: Dataset[]
  errors: Record<string, string>
}

async function searchDatasets(keyword: string, limit: number): Promise<SearchResponse> {
  const params = new URLSearchParams({ keyword, limit: String(limit) })
  const res = await fetch(`/api/search?${params}`)

  if (!res.ok) throw new Error(`Search failed (${res.status})`)

  return res.json()
}

export default function App() {
  const [text, setText] = useState('')
  const [keyword, setKeyword] = useState('')
  
  const queryClient = useQueryClient()
  const [version, setVersion] = useState(0)

  const params = useParams()
  const navigate = useNavigate()
  const projectId = Number(params.projectId)
  const project = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => request(`/api/projects/${projectId}`),
  })
  const datasets: { id: number; name: string }[] = project.data?.datasets ?? []
  // only show a dataset that belongs to this project
  const datasetId = datasets.find(d => d.id === Number(params.datasetId))?.id ?? null

  const [tab, setTab] = useState<'search' | 'data'>(params.datasetId ? 'data' : 'search')

  const [marked, setMarked] = useState<{ id: number | null; columns: string[] }>({ id: null, columns: [] })
  const dropping = marked.id === datasetId ? marked.columns : []

  const [apiKey, setApiKey] = useApiKey()

  const [limit, setLimit] = useState(5)

  const { data, error, isFetching } = useQuery({
    queryKey: ['search', keyword, limit],
    queryFn: () => searchDatasets(keyword, limit),
    enabled: keyword !== '',
    placeholderData: keepPreviousData, // keeps the list on screen while loading
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    setKeyword(text.trim())
    setLimit(5)
  }

  function refresh(){
    queryClient.invalidateQueries({ queryKey: ['preview', datasetId] })
    queryClient.invalidateQueries({ queryKey: ['columns', datasetId] })
    setVersion(v => v + 1)
  }

  return (
    <main data-tab={tab}>
      <header>
      <h1><Link to="/">Dataset Builder</Link>{project.data && ` / ${project.data.name}`}</h1>
      <ApiKeyInput value={apiKey} onChange={setApiKey} />
      </header>

      <nav>
        <button aria-pressed={tab === 'search'} onClick={() => setTab('search')}>Search</button>
        <button aria-pressed={tab === 'data'} onClick={() => setTab('data')}>Data</button>
      </nav>

      <section className="search-pane">
      <form onSubmit={submit}>
        <input
          value={text}
          onChange={e => setText(e.target.value)}
          placeholder="Search datasets, e.g. climate"
        />

        <button type="submit">Search</button>
      </form>

      {isFetching && <p>Searching…</p>}

      {error && <p>{error.message}</p>}

      {data && Object.keys(data.errors).length > 0 && (
        <p>
          Couldn’t reach: {Object.keys(data.errors).join(', ')}
        </p>
      )}

      {data?.results.length === 0 && (
        <p>No datasets found. Try another keyword.</p>
      )}

      <ul>
        {data?.results.map(d => (
          <li key={`${d.source}:${d.url}:${d.name}`}>
            <a
              href={d.url}
              target="_blank"
              rel="noreferrer"
            >
              {d.name}
            </a>

            <small> {d.source}</small>

            <p>{d.description}</p>

            <ImportButton source={d.source} name={d.name} url={d.url} projectId={projectId} apiKey={apiKey}
                onImported={async id => {
                  await queryClient.invalidateQueries({ queryKey: ['project', projectId] })
                  setTab('data')
                  navigate(`/projects/${projectId}/datasets/${id}`)
                }}
              />
          </li>
        ))}
      </ul>

      {data && data.results.length > 0 && limit < 25 && (
        <button className="plain" disabled={isFetching} onClick={() => setLimit(limit + 5)}>
          Show more
        </button>
      )}
      </section>

      <section className="data-pane">
      {project.error && <p>{project.error.message}</p>}

      {datasets.length > 0 && (
        <div className="saved">
          {datasets.map(d => (
            <NavLink key={d.id} to={`/projects/${projectId}/datasets/${d.id}`}>
              {d.name} #{d.id}
            </NavLink>
          ))}
        </div>
      )}

      {datasetId === null && (
        <p className="empty">
          {datasets.length ? 'Open a saved dataset, or import another.' : 'Import a dataset to see its rows here.'}
        </p>
      )}

      {/* Imported dataset table */}
      {datasetId !== null && (
        <>
          <EditPanel key={`edit-${datasetId}`} id={datasetId} apiKey={apiKey}
            onChanged={refresh} />
          <DataTable key={`${datasetId}-${version}`} id={datasetId}
            dropping={dropping} />
          <div className="tools">
            <AgentPanel key={`agent-${datasetId}`} id={datasetId} apiKey={apiKey}
              onDropping={columns => setMarked({ id: datasetId, columns })} onChanged={refresh} />
            <SqlPanel key={`sql-${datasetId}`} id={datasetId} apiKey={apiKey}
              onChanged={refresh} />
          </div>
          <HistoryPanel key={`history-${datasetId}`} id={datasetId} version={version}
            apiKey={apiKey} onChanged={refresh} />
        </>
      )}
      </section>
    </main>
  )
}
