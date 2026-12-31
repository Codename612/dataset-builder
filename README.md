# Dataset Builder

A command-line tool that searches several public dataset catalogs at once, saves the results to a local SQLite database, and previews a chosen dataset from Hugging Face.

## Sources

- Hugging Face Datasets
- Zenodo
- data.gov
- open.canada.ca
- Harvard Dataverse

## Requirements

- Python 3
- `requests`
- `datasets` (Hugging Face)

```bash
pip install requests datasets
```

## Usage

```bash
python main.py
```

1. Enter a keyword, such as `climate`.
2. Enter the maximum number of results per source.
3. Review the numbered list of datasets found.
4. Enter the index of a dataset to stream and preview its first 5 rows.

Type `exit` at the keyword prompt to quit.

## Files

- `search.py`: Queries each source concurrently and normalizes results into `source`, `name`, `url`, and `description`. Failed sources are reported as errors and don't stop the others.
- `sql_data_handler.py`: Saves results to `databases.db` in a `datasets` table. Rows are keyed by URL, so repeat searches update existing entries.
- `main.py`: The interactive loop that ties search, storage, and preview together.

## Configuration

data.gov requests use `DEMO_KEY` by default, which is heavily rate limited. For more reliable results, get a free key at https://api.data.gov/signup and set it:

```bash
export DATAGOV_API_KEY=your_key_here
```

## Notes

- Preview uses `datasets.load_dataset` in streaming mode, so it only downloads the rows shown.
- Previews currently work best for Hugging Face results. Other sources may not match a Hugging Face dataset name.