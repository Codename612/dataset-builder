import os
import tempfile

from azure.storage.blob import BlobServiceClient
from huggingface_hub import HfApi, hf_hub_download

MAX_BYTES = 100 * 1024 * 1024

def save_originals(name):
    info = HfApi().dataset_info(name, files_metadata=True)
    total = sum(f.size or 0 for f in info.siblings)
    if total > MAX_BYTES:
        raise ValueError(f"Dataset is {total / 1e6:.0f} MB, over the limit")

    service = BlobServiceClient.from_connection_string(os.environ["AZURE_STORAGE_CONNECTION_STRING"])
    container = service.get_container_client("originals")

    saved = []
    with tempfile.TemporaryDirectory() as tmp:
        for f in info.siblings:
            path = hf_hub_download(name, f.rfilename, repo_type="dataset", revision=info.sha, local_dir=tmp)
            blob = f"{name}/{f.rfilename}"
            with open(path, "rb") as data:
                container.upload_blob(blob, data, overwrite=True)
            saved.append(blob)
    return saved