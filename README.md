# Dataset Builder (README CURRENTLY OUTDATED)

A web app for finding public datasets, importing Hugging Face datasets into PostgreSQL, and editing them by hand or with an AI agent that proposes changes for you to approve.

Built with FastAPI, PostgreSQL, React and TypeScript, and the OpenAI API.

## Demo


https://github.com/user-attachments/assets/c93c653f-c9bb-41a5-8af6-3802b884a06b


## Features

- **Search** five catalogs at once: Hugging Face, Zenodo, data.gov, open.canada.ca and Harvard Dataverse. A source that fails is reported without stopping the others. Results are saved to PostgreSQL.
- **Import** up to 1,000 rows of a Hugging Face dataset. Other sources are search-only.
- **Browse** imported rows in a paginated table.
- **Edit** by dropping a column, or by keeping only the rows that match a condition (`eq`, `ne`, `gt`, `lt`, `contains`).
- **Ask the agent** for changes in plain English. It reads the columns and a few sample rows, then proposes edits. Nothing is changed until you click Apply.

> **Edits are permanent.** They modify the imported copy in the database and there is no undo. Import the dataset again to start over.

## Requirements

- Python 3.12+
- Node.js 24 (the version used in CI)
- PostgreSQL
- An OpenAI API key (for the agent only)

## Setup

```bash
git clone https://github.com/Codename612/dataset-builder
cd dataset-builder

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cd frontend && npm ci && cd ..
```

For a local database with the default connection string:

```bash
docker run -d --name dataset-pg -e POSTGRES_PASSWORD=devpass -p 5432:5432 postgres
```

Tables are created when the app starts.

## Configuration

Set these as environment variables.

| Variable | Needed for | Default |
|---|---|---|
| `IMPORT_API_KEY` | Importing, editing and the agent. Choose any secret. If unset, these requests are rejected. | none |
| `OPENAI_API_KEY` | The agent | none |
| `DATABASE_URL` | PostgreSQL connection. Falls back to `AZURE_POSTGRESQL_CONNECTIONSTRING`. | `postgresql://postgres:devpass@localhost:5432/postgres` |
| `AGENT_MODEL` | Choosing the agent's model | `gpt-6-luna` |
| `DATAGOV_API_KEY` | Higher data.gov rate limits ([free key](https://api.data.gov/signup)) | `DEMO_KEY` (heavily rate limited) |
| `AZURE_STORAGE_CONNECTION_STRING` | The `/api/originals` endpoint | none |

## Running

**Development** (two terminals):

```bash
# Terminal 1: API on http://127.0.0.1:8000
export IMPORT_API_KEY=choose-a-secret
export OPENAI_API_KEY=your-openai-key
uvicorn app:app --reload

# Terminal 2: UI, proxies /api to port 8000
cd frontend
npm run dev
```

Open the URL Vite prints.

**Single server:**

```bash
cd frontend && npm run build && cd ..
uvicorn app:app
```

FastAPI serves the built UI at http://127.0.0.1:8000.

## Using the app

1. Enter your `IMPORT_API_KEY` value in the **API key** box.
2. Search for a keyword, such as `climate`.
3. Click **Import** on a Hugging Face result.
4. Edit with the column and filter controls, or type a request such as `keep rows with price over 10`.
5. For agent requests, review the proposed actions, then click **Apply** or **Discard**.

## API

Interactive docs are at `/docs`. Endpoints marked "Key" require an `X-Api-Key` header matching `IMPORT_API_KEY`.

| Method | Path | Key | Purpose |
|---|---|---|---|
| GET | `/api/search` | No | Search all catalogs (`keyword`, `limit` 1–25 per source) |
| GET | `/api/preview` | No | Read imported rows (`dataset_id`, `limit`, `offset`) |
| GET | `/api/columns` | No | List columns and their JSON types |
| POST | `/api/import` | Yes | Import a Hugging Face dataset (`name`, `config`, `split`, `cap` up to 1,000) |
| POST | `/api/drop-column` | Yes | Remove a column |
| POST | `/api/filter` | Yes | Keep matching rows and delete the rest |
| POST | `/api/agent/plan` | Yes | Propose edits from a prompt |
| POST | `/api/agent/apply` | Yes | Run approved edits |
| POST | `/api/originals` | Yes | Copy a Hugging Face dataset's files (up to 100 MB) to Azure Blob Storage |

`/api/originals` has no button in the UI and expects a blob container named `originals` to exist.

## How the agent stays in bounds

- It can only read columns, preview rows, filter rows and drop columns. It writes no SQL.
- Planning never modifies data.
- Approved actions are all validated before any of them runs. They then run in order and stop at the first failure. Earlier actions are not rolled back.
- Dataset contents are treated as untrusted in the agent's instructions, and long values are truncated in previews.

## Deployment

Pushes to `master` build the frontend and deploy to Azure Web App through GitHub Actions (`.github/workflows/`).

## Current limitations

- Search and preview endpoints are public, so anyone who can reach a deployment can read imported rows.
- There are no user accounts, and imports all go into one default project.
- Downloads (CSV or JSON) contain the edited working copy, so at most the 1,000 imported rows.
- The UI imports the default configuration's `train` split. Use the API for another configuration or split.
