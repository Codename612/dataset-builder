import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'

type Dataset = { source: string; name: string; url: string; description: string }
type SearchResponse = { results: Dataset[]; errors: Record<string, string> }

async function searchDatasets(keyword: string): Promise<SearchResponse> {
  const params = new URLSearchParams({ keyword, limit: '5' })
  const res = await fetch(`/api/search?${params}`)
  if (!res.ok) throw new Error(`Search failed (${res.status})`)
  return res.json()
}

export default function App() {
  const [text, setText] = useState('')
  const [keyword, setKeyword] = useState('')
  const { data, error, isFetching } = useQuery({
    queryKey: ['search', keyword],
    queryFn: () => searchDatasets(keyword),
    enabled: keyword !== '',
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    setKeyword(text.trim())
  }

  return (
    <main>
      <h1>Dataset Builder</h1>
      <form onSubmit={submit}>
        <input value={text} onChange={e => setText(e.target.value)}
               placeholder="Search datasets, e.g. climate" />
        <button>Search</button>
      </form>

      {isFetching && <p>Searching…</p>}
      {error && <p>{error.message}</p>}
      {data && Object.keys(data.errors).length > 0 && (
        <p>Couldn’t reach: {Object.keys(data.errors).join(', ')}</p>
      )}
      {data?.results.length === 0 && <p>No datasets found. Try another keyword.</p>}

      <ul>
        {data?.results.map(d => (
          <li key={`${d.source}:${d.url}:${d.name}`}>
            <a href={d.url} target="_blank" rel="noreferrer">{d.name}</a>
            <small> {d.source}</small>
            <p>{d.description}</p>
          </li>
        ))}
      </ul>
    </main>
  )
}