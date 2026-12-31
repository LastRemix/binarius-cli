"""Foreground server ownership. Only the parent can terminate its child."""

import json
import os
import socket
import subprocess
import threading
import time
import uuid
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _lock(f):
    if os.name == "nt":
        import msvcrt

        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _active(path):
    try:
        with path.with_suffix(".lock").open("r+b") as lock:
            try:
                _lock(lock)
            except (PermissionError, BlockingIOError):
                return True
    except FileNotFoundError:
        pass
    return False


def running(root):
    for path in sorted((root / "runtime").glob("*.json")):
        try:
            if _active(path):
                yield path, json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue


def stop(root, name):
    entries = [p for p, info in running(root) if name in info["ids"]]
    if not entries:
        raise ValueError("No managed server for that model")
    for path in entries:
        path.with_suffix(".stop").touch()
    limit = time.monotonic() + 15
    while any(_active(p) for p in entries):
        if time.monotonic() >= limit:
            raise RuntimeError("Server did not confirm shutdown")
        time.sleep(0.05)


def ready(port, model):
    conn = HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        conn.request("GET", "/v1/models")
        response = conn.getresponse()
        if response.status == 200:
            ids = [m["id"] for m in json.loads(response.read(1048576))["data"]]
            if model in ids:
                return ids
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        pass
    finally:
        conn.close()
    return []


@contextmanager
def server(root, argv, model, port, *, temporary=False):
    folder = root / "runtime"
    folder.mkdir(exist_ok=True, mode=0o700, parents=True)
    path = folder / (uuid.uuid4().hex + ".json")
    signal = path.with_suffix(".stop")
    lock = path.with_suffix(".lock")
    done = threading.Event()
    with socket.socket() as check:
        check.bind(("127.0.0.1", port))
    child = subprocess.Popen(
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL if temporary else None
    )

    def watch():
        while child.poll() is None and not done.wait(0.1):
            if signal.exists():
                break
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(6)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()

    worker = threading.Thread(target=watch, daemon=True)
    worker.start()
    try:
        with lock.open("x+b") as lease:
            lease.write(b"1")
            lease.flush()
            _lock(lease)
            try:
                until = time.monotonic() + 300
                while child.poll() is None:
                    ids = ready(port, model)
                    if ids:
                        data = dict(ids=ids, port=port, pid=child.pid)
                        tmp = path.with_suffix(".tmp")
                        tmp.write_text(json.dumps(data), encoding="utf-8")
                        tmp.replace(path)
                        break
                    if time.monotonic() > until:
                        raise RuntimeError("Timed out waiting for the requested model")
                    time.sleep(0.1)
                if temporary and child.poll() is not None:
                    raise RuntimeError("Model server exited before it was ready")
                yield child, signal
            finally:
                done.set()
                worker.join()
    finally:
        done.set()
        worker.join()
        for item in (path, signal, lock, path.with_suffix(".tmp")):
            item.unlink(missing_ok=True)
