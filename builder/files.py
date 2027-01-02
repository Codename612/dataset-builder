"""Downloads and parses data files for the non-Hugging Face sources."""
import csv
import io
import ipaddress
import json
import socket
from urllib.parse import urljoin, urlparse

import requests

MAX_BYTES = 25 * 1024 * 1024
FORMATS = ("csv", "tsv", "tab", "jsonl", "json")


def file_format(file):
    for text in (file.get("name"), file.get("format")):
        ext = (text or "").lower().split("/")[-1].split(".")[-1]
        if ext in FORMATS:
            return ext
    return None


def _check_public(url):
    # file links are published by third parties: never let them reach our network
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("Unsupported file URL")
    for info in socket.getaddrinfo(parts.hostname, None):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("File URL points to a private address")


def download(url):
    """Returns (bytes, truncated). Redirects are followed by hand to check each one."""
    for _ in range(5):
        _check_public(url)
        with requests.get(url, stream=True, timeout=30, allow_redirects=False) as res:
            if res.is_redirect:
                url = urljoin(url, res.headers["location"])
                continue
            res.raise_for_status()
            body = bytearray()
            for chunk in res.iter_content(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    return bytes(body[:MAX_BYTES]), True
            return bytes(body), False
    raise ValueError("Too many redirects")


def _number(text):
    digits = text.lstrip("+-")
    if "_" in text or (len(digits) > 1 and digits[0] == "0" and digits[1] != "."):
        return None  # keep codes such as 007 as text
    for kind in (int, float):
        try:
            return kind(text)
        except ValueError:
            pass
    return None


def _convert(rows):
    """CSV values are all text. Make a column numeric only if every value is a number."""
    for column in rows[0] if rows else []:
        values = [r[column] for r in rows if r[column] not in (None, "")]
        numeric = bool(values) and all(_number(v) is not None for v in values)
        for r in rows:
            if r[column] in (None, ""):
                r[column] = None
            elif numeric:
                r[column] = _number(r[column])
    return rows


def parse(body, fmt, cap, truncated=False):
    if truncated:
        if fmt == "json":
            raise ValueError("JSON file is larger than 25 MB")
        body = body[:body.rfind(b"\n") + 1]  # drop the partial last line
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = body.decode("cp1252", "replace")
    if text.lstrip().startswith("<"):
        raise ValueError("The link returned a web page, not a data file")

    if fmt == "json":
        data = json.loads(text)
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise ValueError("JSON file must be a list of objects")
        return data[:cap]
    if fmt == "jsonl":
        lines = [line for line in text.split("\n") if line.strip()][:cap]
        data = [json.loads(line) for line in lines]
        if not all(isinstance(r, dict) for r in data):
            raise ValueError("Each JSONL line must be an object")
        return data

    csv.field_size_limit(MAX_BYTES)
    reader = csv.reader(io.StringIO(text, newline=""),
                        delimiter="\t" if fmt in ("tsv", "tab") else ",")
    header, names = next(reader, []), []
    for i, name in enumerate(header):
        name = base = name.strip() or f"column_{i + 1}"
        n = 2
        while name in names:
            name, n = f"{base}_{n}", n + 1
        names.append(name)
    rows = []
    for values in reader:
        if not values:
            continue
        values += [""] * (len(names) - len(values))
        rows.append(dict(zip(names, values)))
        if len(rows) == cap:
            break
    return _convert(rows)


def _dataverse_files(url):
    pid = url.replace("https://doi.org/", "doi:").replace("https://hdl.handle.net/", "hdl:")
    res = requests.get("https://dataverse.harvard.edu/api/datasets/:persistentId/",
                       params={"persistentId": pid}, timeout=15)
    res.raise_for_status()
    return [{"name": f["dataFile"]["filename"],
             "url": f"https://dataverse.harvard.edu/api/access/datafile/{f['dataFile']['id']}"}
            for f in res.json()["data"]["latestVersion"]["files"]
            if not f.get("restricted")]


def load_rows(source, url, files, cap):
    """Returns (rows, file name) from the first file that can be read."""
    if source == "harvard_dataverse":
        files = _dataverse_files(url)
    usable = [f for f in files or [] if f.get("url") and file_format(f)]
    if not usable:
        raise ValueError("No CSV, TSV, JSON or JSONL file found in this dataset")
    error = "No rows found in the data files"
    for f in usable[:3]:  # some links are dead, so try a few
        try:
            body, truncated = download(f["url"])
            rows = parse(body, file_format(f), cap, truncated)
            if rows:
                return rows, f.get("name") or f["url"]
        except (requests.RequestException, OSError, ValueError, csv.Error) as e:
            error = f"{type(e).__name__}: {e}"
    raise ValueError(error)
