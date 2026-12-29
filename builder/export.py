import itertools
import json
from pathlib import Path
import pandas as pd
import zipfile

import requests
from datasets import load_dataset

OUT = Path("data")

MAX_BYTES = 100 * 1024 * 1024

def _download(url, filename):
    path = OUT / Path(filename).name
    print(f"  Downloading {path.name} ...", flush=True)
    size = 0
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                size += len(chunk)
                if size > MAX_BYTES:
                    break
                f.write(chunk)
                print(f"    {size / 1e6:.0f} MB", end="\r", flush=True)
    if size > MAX_BYTES:
        path.unlink()
        print(f"  Skipped {path.name}: over 100 MB")
        return None
    return path

def _json(url, **params):
    r=requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()

def _load(path):
    ext = path.suffix.lower()
    if ext == ".csv":
        try:
            return pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
        except UnicodeDecodeError:
            return pd.read_csv(path, encoding="latin-1", low_memory=False)
    if ext == ".jsonl":
        return pd.read_json(path, lines=True)
    if ext == ".json":
        return pd.read_json(path)
    if ext == ".xlsx":
        return pd.read_excel(path)  # needs openpyxl; first sheet only
    raise ValueError(f"unsupported file type {ext}")

def export(dataset, rows=1000):
    OUT.mkdir(exist_ok=True)
    source, url, name = dataset['source'], dataset['url'], dataset['name']
    last = url.rstrip("/").split("/")[-1]

    if source == "huggingface":
        data = load_dataset(name, split="train", streaming=True)
        path = OUT / (name.replace("/", "_") + ".jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for row in itertools.islice(data, rows):
                f.write(json.dumps(row, default=str) + "\n")
        return [path]

    if source == "open.canada.ca":
        pkg = _json("https://open.canada.ca/data/api/3/action/package_show", id=last)
        return [_download(res["url"], res["url"].split("?")[0])
                for res in pkg["result"]["resources"]
                if res.get("format", "").upper() in ("CSV", "JSON", "XLSX")]

    if source == "zenodo":
        record = _json(f"https://zenodo.org/api/records/{last}")
        return [_download(f["links"]["self"], f["key"]) for f in record["files"]]

    if source == "harvard_dataverse":
        doi = "doi:" + url.split("doi.org/")[-1]
        base = "https://dataverse.harvard.edu/api"
        info = _json(f"{base}/datasets/:persistentId/", persistentId=doi)
        return [_download(f"{base}/access/datafile/{f['dataFile']['id']}",
                          f["dataFile"]["filename"])
                for f in info["data"]["latestVersion"]["files"]]

    raise ValueError(f"Export not supported yet for {source}")

def combine(paths, out="combined.csv"):
    frames = []
    for path in paths:
        if path is None:
            continue
        print(f"Combining {path.name} ...", flush=True)
        try:
            frame = _load(path)
            frame['source_file'] = path.name
            frames.append(frame)
        except Exception as e:
            print(f"Skipped {path.name}: {e}")
    if not frames:
        raise ValueError("nothing could be combined")
    pd.concat(frames, ignore_index=True).to_csv(OUT / out, index=False)
    return OUT / out

def bundle(paths, out="datasets.zip"):
    with zipfile.ZipFile(OUT/out, "w", zipfile.ZIP_DEFLATED) as z:
        for i, path in enumerate(paths):
            z.write(path, f"{i}_{path.name}")
    return OUT / out