from huggingface_hub import snapshot_download

snapshot_download(
    repo_id="BAAI/bge-small-en-v1.5",
    local_dir="models/bge-small-en-v1.5",
)