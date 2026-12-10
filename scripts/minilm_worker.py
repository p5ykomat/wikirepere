"""MiniLM inference process for Toolforge's Debian 13 image."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from time import sleep, time
from urllib.request import Request, urlopen

REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
HF = f"https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/{REVISION}/"
DEBIAN = "https://deb.debian.org/debian/"
ARTIFACTS = {
    "onnx/model_quint8_avx2.onnx": "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
}


@contextmanager
def lock(path):
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def verified_file(url, destination, checksum):
    if destination.exists():
        with destination.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == checksum:
                return
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            request = Request(url, headers={"User-Agent": "WikiRepere/1.1 (https://wikirepere.toolforge.org/)"})
            with urlopen(request, timeout=40) as response:
                digest = hashlib.sha256()
                while chunk := response.read(1024 * 1024):
                    digest.update(chunk)
                    handle.write(chunk)
            handle.close()
            if digest.hexdigest() != checksum:
                raise ValueError(f"Empreinte invalide pour {destination.name}")
            temp.replace(destination)
        finally:
            temp.unlink(missing_ok=True)


def install(directory, manifest):
    library = directory / "runtime"
    library.mkdir(mode=0o700, parents=True, exist_ok=True)
    metadata = manifest.read_bytes()
    destination = library / hashlib.sha256(metadata).hexdigest()
    with lock(library / "install.lock"):
        if not destination.exists():
            with tempfile.TemporaryDirectory(dir=library) as staging:
                folder = Path(staging)
                for package in json.loads(metadata):
                    if not package["filename"].startswith("pool/main/"):
                        raise ValueError("Paquet hors Debian main")
                    archive = folder / Path(package["filename"]).name
                    verified_file(DEBIAN + package["filename"], archive, package["sha256"])
                    subprocess.run(["dpkg-deb", "-x", str(archive), str(folder / "extracted")], check=True)
                    archive.unlink()
                (folder / "extracted").rename(destination)
        assets = directory / "model"
        assets.mkdir(mode=0o700, exist_ok=True)
        for name, checksum in ARTIFACTS.items():
            verified_file(HF + name, assets / Path(name).name, checksum)
    print(destination)


def load_model(directory):
    import onnxruntime as ort
    import sentencepiece as spm

    assets = directory / "model"
    tokenizer = spm.SentencePieceProcessor(model_file=str(assets / "sentencepiece.bpe.model"))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    model = ort.InferenceSession(str(assets / "model_quint8_avx2.onnx"), sess_options=options,
                                 providers=["CPUExecutionProvider"])
    return tokenizer, model


def embedding_matrix(tokenizer, model, texts):
    import numpy as np

    vectors = []
    for start in range(0, len(texts), 8):
        batch = [[0, *[3 if t == tokenizer.unk_id() else t + 1 for t in tokenizer.encode(text)[:126]], 2]
                 for text in texts[start:start + 8]]
        width = max(map(len, batch))
        masks = np.array([[1] * len(seq) + [0] * (width - len(seq)) for seq in batch], dtype=np.int64)
        values = {
            "input_ids": np.array([seq + [1] * (width - len(seq)) for seq in batch], dtype=np.int64),
            "attention_mask": masks, "token_type_ids": np.zeros_like(masks),
        }
        hidden = model.run(None, {spec.name: values[spec.name] for spec in model.get_inputs()})[0]
        vector = (hidden * masks[:, :, None]).sum(axis=1) / masks.sum(axis=1)[:, None]
        vectors.extend(vector / np.linalg.norm(vector, axis=1, keepdims=True))
    matrix = np.stack(vectors)
    return (matrix @ matrix.T).round(6).tolist()


def process_pending(directory, pending, tokenizer, model):
    key = pending.name.partition(".")[0]
    target = directory / f"{key}.output.json"
    try:
        if target.exists() or time() - pending.stat().st_mtime > 120:
            return
        body = json.loads(pending.read_text(encoding="utf-8"))
        texts = body["texts"]
        if body["version"] != REVISION or not isinstance(texts, list) or not 1 <= len(texts) <= 30:
            raise ValueError("lot invalide")
        if any(not isinstance(text, str) or not text or len(text) > 420 for text in texts):
            raise ValueError("extrait invalide")
        matrix = embedding_matrix(tokenizer, model, texts)
        temporary = target.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps({"version": REVISION, "matrix": matrix}, allow_nan=False),
                                 encoding="utf-8")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"MiniLM lot indisponible: {type(exc).__name__}", file=sys.stderr, flush=True)
    finally:
        pending.unlink(missing_ok=True)


def serve(directory):
    ready = directory / "ready"
    with lock(directory / "worker.lock"):
        try:
            tokenizer, model = load_model(directory)
            last_prune = 0
            while True:
                ready.touch()
                if time() - last_prune > 600:
                    for result in directory.glob("*.output.json"):
                        if time() - result.stat().st_mtime > 86400:
                            result.unlink(missing_ok=True)
                    last_prune = time()
                for pending in sorted(directory.glob("*.input.json")):
                    if re.fullmatch(r"[a-f0-9]{64}\.input\.json", pending.name):
                        process_pending(directory, pending, tokenizer, model)
                sleep(1)
        finally:
            ready.unlink(missing_ok=True)


if __name__ == "__main__":
    os.umask(0o077)
    directory = Path(sys.argv[2])
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if sys.argv[1] == "install":
        install(directory, Path(__file__).with_name("minilm-debian-packages.json"))
    elif sys.argv[1] == "serve":
        serve(directory)
