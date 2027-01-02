import re
import html
from concurrent.futures import ThreadPoolExecutor
import os

import requests

TIMEOUT = 15

def _get(url, params, headers=None):
    response = requests.get(url, params=params, headers=headers, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()

def _record(source, title, url, description, files=None):
    text = re.sub(r"<[^>]+>", "", html.unescape(description or ""))
    return {
        "source": source,
        "name": title or "(untitled)",
        "url": url or "",
        "description": " ".join(text.split())[:300],
        "files": files or []
    }

def search_huggingface(keyword, limit):
    data = _get("https://huggingface.co/api/datasets",
                {"search": keyword, "limit": limit, "full": "true"})
    return [_record("huggingface", d["id"],
                    f"https://huggingface.co/datasets/{d['id']}",
                    d.get("description"))
            for d in data]


def search_zenodo(keyword, limit):
    data = _get("https://zenodo.org/api/records",
                {"q": keyword, "type": "dataset", "size": min(limit, 25)})
    return [_record("zenodo", r["metadata"].get("title"),
                    r.get("links", {}).get("self_html"),
                    r["metadata"].get("description"),
                    [{"name": f.get("key"), "url": f.get("links", {}).get("self")}
                     for f in r.get("files", [])])
            for r in data["hits"]["hits"]]


#TODO: set up demo key
def search_datagov(keyword, limit):
    # Free key: https://api.data.gov/signup (DEMO_KEY is heavily rate limited)
    data = _get("https://api.gsa.gov/technology/datagov/v4/search",
                {"q": keyword, "per_page": limit},
                {"X-Api-Key": os.getenv("DATAGOV_API_KEY", "DEMO_KEY")})
    return [_record("data.gov", d.get("title"),
                    d.get("dcat", {}).get("landingPage")
                    or f"https://catalog.data.gov/dataset/{d.get('slug', '')}",
                    d.get("description"),
                    [{"name": (x.get("downloadURL") or "").split("?")[0].split("/")[-1],
                      "format": x.get("mediaType"), "url": x.get("downloadURL")}
                     for x in d.get("dcat", {}).get("distribution") or []])
            for d in data["results"]]


def search_open_canada(keyword, limit):
    data = _get("https://open.canada.ca/data/api/3/action/package_search",
                {"q": keyword, "rows": limit})
    return [_record("open.canada.ca", d.get("title"),
                    f"https://open.canada.ca/data/en/dataset/{d['id']}",
                    d.get("notes"),
                    [{"name": x.get("url", "").split("/")[-1],
                      "format": x.get("format"), "url": x.get("url")}
                     for x in d.get("resources", [])])
            for d in data["result"]["results"]]


def search_dataverse(keyword, limit):
    data = _get("https://dataverse.harvard.edu/api/search",
                {"q": keyword, "type": "dataset", "per_page": limit})
    return [_record("harvard_dataverse", d.get("name"), d.get("url"),
                    d.get("description"))
            for d in data["data"]["items"]]


SOURCES = {
    "huggingface": search_huggingface,
    "zenodo": search_zenodo,
    "data.gov": search_datagov,
    "open.canada.ca": search_open_canada,
    "harvard_dataverse": search_dataverse,
}


def search(keyword, limit=5, sources = None):
    keyword = keyword.strip()
    if not keyword or limit < 1:
        raise ValueError("keyword must be non-empty and limit must be at least 1")
    names = list(sources or SOURCES)

    results, errors = [], {}
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        futures = {name: pool.submit(SOURCES[name], keyword, limit) for name in names}
        for name, future in futures.items():
            try:
                results.extend(future.result()[:limit])
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                errors[name] = f"{type(exc).__name__}: {exc}"
    return results, errors
