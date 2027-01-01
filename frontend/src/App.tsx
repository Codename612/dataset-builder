import { useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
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

async function searchDatasets(keyword: string): Promise<SearchResponse> {
  const params = new URLSearchParams({ keyword, limit: '5' })
  const res = await fetch(`/api/search?${params}`)

  if (!res.ok) throw new Error(`Search failed (${res.status})`)

  return res.json()
}

export default function App() {
  const [text, setText] = useState('')
  const [keyword, setKeyword] = useState('')
  
  const queryClient = useQueryClient()
  const [version, setVersion] = useState(0)

  const [dropping, setDropping] = useState<string[]>([])

  // API key and imported dataset state
  const [apiKey, setApiKey] = useState(
    () => sessionStorage.getItem('apiKey') ?? ''
  )

  const [datasetId, setDatasetId] = useState<number | null>(null)

  const { data, error, isFetching } = useQuery({
    queryKey: ['search', keyword],
    queryFn: () => searchDatasets(keyword),
    enabled: keyword !== '',
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    setKeyword(text.trim())
  }

  function refresh(){
    queryClient.invalidateQueries({ queryKey: ['preview', datasetId] })
    queryClient.invalidateQueries({ queryKey: ['columns', datasetId] })
    setVersion(v => v + 1)
  }

  return (
    <main>
      <h1>Dataset Builder</h1>

      {/* API key input */}
      <input
        type="password"
        placeholder="API key"
        value={apiKey}
        onChange={e => {
          setApiKey(e.target.value)
          sessionStorage.setItem('apiKey', e.target.value)
        }}
      />

      {/* Imported dataset table */}
      {datasetId !== null && (
        <>
          <EditPanel key={`edit-${datasetId}`} id={datasetId} apiKey={apiKey}
            onChanged={refresh} />
          <AgentPanel key={`agent-${datasetId}`} id={datasetId} apiKey={apiKey}
            onDropping={setDropping} onChanged={refresh} />
          <DataTable key={`${datasetId}-${version}`} id={datasetId}
            dropping={dropping} />
        </>
      )}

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

            {/* Hugging Face import button */}
            {d.source === 'huggingface' && (
              <ImportButton name={d.name} apiKey={apiKey}
                onImported={id => { setDatasetId(id); setDropping([]) }}
              />
            )}
          </li>
        ))}
      </ul>
    </main>
  )
}
