"""Single-file registry transfers. Only push() can initiate an upload."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import tempfile
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

_HEADERS = {".gguf": b"GGUF", ".binarius": b"NINFER\0\3"}
_CHUNK = 1024 * 1024
_MAX_JSON = 8 * _CHUNK
_TIMEOUT = 120
_METADATA = {
    "application/vnd.ollama.image." + name
    for name in ("license", "template", "system", "params", "messages", "prompt")
}
_PART = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
_HF = re.compile(rf"hf://({_PART}/{_PART})(?:@({_PART}))?/(.+)")
_OLLAMA = re.compile(rf"ollama://(?:({_PART})/)?({_PART})(?::({_PART}))?")
_RESERVED = re.compile(r"(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])", re.I)


def _hf_ref(ref):
    match = _HF.fullmatch(ref)
    if not match:
        raise ValueError("Expected hf://owner/repo[@revision]/file")
    repo, rev, filename = match.groups()
    for part in filename.split("/"):
        if (
            not re.fullmatch(r"[\w.-][\w. -]*", part)
            or part.endswith((".", " "))
            or _RESERVED.fullmatch(part.split(".")[0].rstrip())
            or part.casefold() in {".git", ".cache"}
        ):
            raise ValueError("Invalid Hub file path")
    if (
        ".." in repo
        or "--" in repo
        or any(p.endswith((".", "-")) for p in repo.split("/"))
        or (rev and (".." in rev or rev.endswith(".")))
        or Path(filename).suffix not in _HEADERS
    ):
        raise ValueError("Invalid Hub reference or unsupported file type")
    return repo, rev, filename


def _ollama_ref(ref):
    match = _OLLAMA.fullmatch(ref)
    if not match or ".." in ref or any(p.endswith(".") for p in match.groups() if p):
        raise ValueError("Expected ollama://[namespace/]model[:tag]")
    namespace, model, tag = match.groups()
    return namespace or "library", model, tag or "latest"


@contextmanager
def _provider(message):
    # Provider exceptions can contain signed URLs, paths or remote error bodies.
    try:
        yield
    except Exception as exc:
        if isinstance(exc, urllib.error.HTTPError):
            exc.close()
        raise RuntimeError(message) from None


def _hub():
    with _provider("Install the optional huggingface_hub package for hf://"):
        import huggingface_hub
    return huggingface_hub


def _check(stream, suffix):
    header = _HEADERS.get(suffix)
    if not header or stream.read(len(header)) != header:
        raise ValueError("Unsupported model or file signature mismatch")
    stream.seek(0)


def _destination(directory, filename):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    if path.exists() or path.is_symlink():
        raise FileExistsError("Destination already exists")
    return path


def _save(stream, path, layer=None):
    # Stage on the destination volume and publish atomically without replacement.
    temporary = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    staged = Path(temporary.name)
    try:
        with temporary:
            sha = hashlib.sha256()
            while True:
                with _provider("Cannot read registry file"):
                    chunk = stream.read(_CHUNK)
                if not chunk:
                    break
                if layer:
                    if temporary.tell() + len(chunk) > layer["size"]:
                        raise ValueError("Oversized GGUF layer")
                    sha.update(chunk)
                temporary.write(chunk)
            if layer and (
                temporary.tell() != layer["size"] or "sha256:" + sha.hexdigest() != layer["digest"]
            ):
                raise ValueError("GGUF layer size or SHA-256 mismatch")
            temporary.seek(0)
            _check(temporary, path.suffix)
        if os.name == "nt":
            staged.rename(path)  # Windows raises FileExistsError if occupied.
        else:
            os.link(staged, path)
        return path
    finally:
        staged.unlink(missing_ok=True)


class _HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if dest.scheme != "https" or not dest.hostname or dest.username is not None:
            raise RuntimeError("Invalid registry redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url):
    with _provider("Ollama registry download failed"):
        request = urllib.request.Request(url)
        if "/manifests/" in url:
            request.add_header("Accept", "application/vnd.docker.distribution.manifest.v2+json")
        return urllib.request.build_opener(_HTTPSRedirect()).open(request, timeout=_TIMEOUT)


def _json(stream):
    data = stream.read(_MAX_JSON + 1)
    if len(data) > _MAX_JSON:
        raise RuntimeError("Registry response too large")
    parsed = json.loads(data)
    if not isinstance(parsed, dict):
        raise RuntimeError("Invalid registry response")
    return parsed


def _layer(base, tag):
    with _get(base + "/manifests/" + tag) as response:
        with _provider("Cannot read Ollama manifest"):
            manifest = _json(response)
    layers = manifest.get("layers")
    if manifest.get("schemaVersion") != 2 or not isinstance(layers, list):
        raise ValueError("Expected a version 2 manifest")
    found = []
    for item in layers:
        kind = item.get("mediaType") if isinstance(item, dict) else None
        if kind == "application/vnd.ollama.image.model":
            found.append(item)
        elif not isinstance(kind, str) or kind not in _METADATA:
            raise ValueError("Unsupported Ollama layer")
    if len(found) != 1:
        raise ValueError("Expected exactly one GGUF model layer")
    layer = found[0]
    if (
        type(layer.get("size")) is not int
        or layer["size"] < 4
        or not isinstance(layer.get("digest"), str)
        or not re.fullmatch(r"sha256:[a-f0-9]{64}", layer["digest"])
    ):
        raise ValueError("Invalid model layer size or SHA-256")
    return layer


def pull(source: str, directory: Path) -> Path:
    """Download one model without replacing any existing destination."""
    if source.startswith("hf://"):
        repo, rev, name = _hf_ref(source)
        path = _destination(directory, Path(name).name)
        hub = _hub()
        with _provider("Hub download failed"):
            cached = hub.hf_hub_download(repo_id=repo, filename=name, revision=rev)
            stream = Path(cached).open("rb")
        with stream:
            return _save(stream, path)

    namespace, model, tag = _ollama_ref(source)
    path = _destination(directory, f"{namespace}-{model}-{tag}.gguf")
    base = f"https://registry.ollama.ai/v2/{namespace}/{model}"
    layer = _layer(base, tag)
    with _get(base + "/blobs/" + layer["digest"]) as stream:
        return _save(stream, path, layer)


def _post(route, payload, size=None):
    # Connect directly to loopback. Never follow a redirect with a model body.
    with _provider("Local Ollama request failed"):
        conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=_TIMEOUT)
        try:
            if size is None:
                payload = json.dumps(payload).encode()
                headers = {"Content-Type": "application/json"}
            else:
                headers = {"Content-Type": "application/octet-stream", "Content-Length": str(size)}
            conn.request("POST", "/api/" + route, payload, headers)
            with conn.getresponse() as response:
                if size is not None:
                    if response.status != 201:
                        raise RuntimeError("Ollama blob upload failed")
                    return None
                return response.status, _json(response)
        finally:
            conn.close()


def _require_absent(model):
    status, result = _post("show", model)
    if status == 200:
        raise RuntimeError("Ollama model already exists locally")
    expected = "model '%s' not found" % model["model"]
    if status != 404 or result.get("error") != expected:
        raise RuntimeError("Cannot confirm that the local Ollama name is free")


def _push_ollama(path, name):
    model = {"model": name}
    with path.open("rb") as stream:
        _check(stream, ".gguf")
        _require_absent(model)
        sha = hashlib.sha256()
        while chunk := stream.read(_CHUNK):
            sha.update(chunk)
        digest = "sha256:" + sha.hexdigest()
        size = stream.tell()
        stream.seek(0)
        _post("blobs/" + digest, stream, size)
    _require_absent(model)
    for action, extra in (("create", {"files": {"model.gguf": digest}}), ("push", {})):
        status, result = _post(action, dict(model, stream=False, **extra))
        if status != 200 or "error" in result or result.get("status") != "success":
            raise RuntimeError(f"Ollama {action} failed")


def push(path: Path, target: str) -> None:
    """Explicit upload. Never create a Hub repository or replace a known local tag."""
    if target.startswith("hf://"):
        repo, rev, name = _hf_ref(target)
        if path.suffix != Path(name).suffix or not path.is_file():
            raise ValueError("Expected a regular file matching the Hub extension")
        with path.open("rb") as stream:
            _check(stream, path.suffix)
        hub = _hub()
        with _provider("Hub upload failed"):
            hub.HfApi().upload_file(
                repo_id=repo, revision=rev, path_in_repo=name, path_or_fileobj=str(path)
            )
        return

    namespace, model, tag = _ollama_ref(target)
    if path.suffix != ".gguf" or not path.is_file():
        raise ValueError("Ollama requires a regular .gguf file")
    _push_ollama(path, f"{namespace}/{model}:{tag}")
