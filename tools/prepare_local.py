"""Opt-in Windows x64 CPU inference: stage official files in .cache, never install globally."""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

DEST = Path(__file__).resolve().parents[1] / ".cache" / "inference"
MODEL = "Qwen3-4B-Q4_K_M.gguf"
WEIGHTS = ("https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/"
           "bc640142c66e1fdd12af0bd68f40445458f3869b/" + MODEL)
WEIGHT_SIZE = 2497280256
WEIGHT_HASH = "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
BINARY = ("https://github.com/ggml-org/llama.cpp/releases/download/"
          "b13718/llama-b13718-bin-win-cpu-x64.zip")
BINARY_HASH = "ca89c205048e38ec40f2408b8b9d1b5092db20c12e1ad4c71596c2c6f96a5c78"
CHUNK = 16 * 1024**2


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def session(url):
    s = requests.Session()
    s.trust_env = False
    s.proxies.update(requests.utils.get_environ_proxies(url))
    s.headers.update({"Accept-Encoding": "identity", "User-Agent": "LEDHOT/1.0 (local CPU model setup)"})
    return s


def unpack_server(dest):
    archive = dest / "llama-b13718-bin-win-cpu-x64.zip"
    if not archive.is_file() or digest(archive) != BINARY_HASH:
        temp = archive.with_suffix(".partial")
        with session(BINARY) as s, s.get(BINARY, timeout=(15, 120), stream=True) as response:
            if response.status_code != 200:
                raise RuntimeError(f"llama.cpp release returned {response.status_code}")
            with temp.open("wb") as f:
                for data in response.iter_content(128 * 1024):
                    f.write(data)
        if digest(temp) != BINARY_HASH:
            raise ValueError("llama.cpp release checksum mismatch")
        temp.replace(archive)
    out = dest / "llama-b13718"
    out.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as package:
        for item in package.infolist():
            name = Path(item.filename).name
            if item.is_dir() or not (name.endswith(".dll") or name in
                    ("llama-server.exe", "llama-cli.exe", "LICENSE", "LICENSE-llama.cpp", "LICENSE.txt")):
                continue
            with package.open(item) as src, (out / name).open("wb") as f:
                shutil.copyfileobj(src, f)
    print("Verified llama.cpp b13718 for Windows x64", flush=True)


def partial(session, path, start, end, total, stop):
    """Append only a verified range, preserving every completed block on disconnect."""
    remaining_errors = 5
    while not stop.is_set():
        size = path.stat().st_size if path.exists() else 0
        cursor = start + size
        if cursor == end + 1:
            return
        if cursor > end:
            raise ValueError(f"Unexpected size: {path.name}")
        try:
            headers = {"Range": f"bytes={cursor}-{end}"}
            with session.get(WEIGHTS, headers=headers, timeout=(15, 65), stream=True) as r:
                if r.status_code in (401, 403, 429):
                    stop.set()
                    raise RuntimeError(f"Model host returned {r.status_code}. Stop and resume later.")
                if 500 <= r.status_code < 600:
                    raise requests.ConnectionError()
                if r.status_code != 206 or r.headers.get("Content-Range") != f"bytes {cursor}-{end}/{total}":
                    raise ValueError("Unexpected range from the model host")
                with path.open("ab") as f:
                    for data in r.iter_content(128 * 1024):
                        if stop.is_set():
                            return
                        if f.tell() + len(data) > end - start + 1:
                            raise ValueError("Excess model bytes")
                        f.write(data)
            if path.stat().st_size != end - start + 1:
                raise requests.ConnectionError()
            return
        except requests.RequestException as error:
            remaining_errors -= 1
            if remaining_errors == 0:
                stop.set()
                raise RuntimeError(f"Resume at {path.name} after {type(error).__name__}") from None
            stop.wait(2 ** (5 - remaining_errors))


def weights(dest, workers):
    final = dest / MODEL
    if final.is_file():
        if digest(final) != WEIGHT_HASH:
            raise ValueError("A different file already exists at the model path")
        print("Verified existing model", flush=True)
        return
    folder = dest / "qwen-partial"
    folder.mkdir(exist_ok=True)
    jobs = [(folder / f"{offset}.part", offset, min(offset + CHUNK, WEIGHT_SIZE) - 1)
            for offset in range(0, WEIGHT_SIZE, CHUNK)]
    local, stop = threading.local(), threading.Event()

    def download(job):
        if not hasattr(local, "session"):
            local.session = session(WEIGHTS)
        try:
            partial(local.session, *job, WEIGHT_SIZE, stop)
        except BaseException:
            stop.set()
            raise

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        try:
            for n, _ in enumerate(pool.map(download, jobs), 1):
                if n % 8 == 0 or n == len(jobs):
                    print(f"{n} / {len(jobs)} parts ready, {time.monotonic()-started:.0f}s", flush=True)
        except BaseException:
            stop.set()
            raise
    temp = folder / "assembled.gguf"
    with temp.open("wb") as f:
        for path, start, end in jobs:
            if path.stat().st_size != end - start + 1:
                raise ValueError(f"Incomplete: {path.name}")
            with path.open("rb") as src:
                shutil.copyfileobj(src, f, 1024**2)
    if digest(temp) != WEIGHT_HASH:
        raise ValueError("Model checksum mismatch. Do not load these weights.")
    temp.replace(final)
    for path, _, _ in jobs:
        path.unlink()
    print("Verified local model", final.name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    if os.name != "nt" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("The optional packaged runtime is for Windows x64 only.")
    DEST.mkdir(parents=True, exist_ok=True)
    if not (DEST / MODEL).exists() and shutil.disk_usage(DEST).free < 2 * WEIGHT_SIZE + 150_000_000:
        raise SystemExit("About 5.2 GB of temporary free space is needed.")
    unpack_server(DEST)
    weights(DEST, args.workers)
