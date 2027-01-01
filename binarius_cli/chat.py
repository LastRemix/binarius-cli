"""Streaming text chat for the Binarius CLI, using only the standard library."""

import json
import os
import sys
from copy import deepcopy
from http.client import HTTPException
from urllib import request
from urllib.error import HTTPError
from urllib.parse import urlsplit

_HELP = """\
/? /help                      Show commands
/bye /exit                    End chat
/clear                        Clear messages
/set system TEXT              Set the system message (omit TEXT to reset)
/set [parameter] KEY VALUE    Set a request option
/show [info|system|parameters|history]
/list                         List available models
/load MODEL                   Select a model and clear messages
/save NAME                    Save a snapshot"""


def _endpoint(url):
    if not isinstance(url, str) or any(c.isspace() for c in url):
        raise ValueError("Expected an HTTP(S) base URL.")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ValueError("Invalid chat URL.") from None
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or port == 0
        or parts.username is not None
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Expected an HTTP(S) base URL without credentials or query.")
    base = url.rstrip("/")
    if base.endswith("/v1/chat/completions"):
        return base
    return base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")


def _json(obj):
    try:
        return json.dumps(obj, allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        raise ValueError("Expected valid JSON values.") from None


def _validate_options(options):
    if not isinstance(options, dict) or not all(isinstance(k, str) and k for k in options):
        raise ValueError("Expected named chat options.")
    if options.keys() & {"stream", "model", "messages"}:
        raise ValueError("Cannot override model, messages or stream.")
    if not isinstance(options.get("enable_thinking", True), bool):
        raise ValueError("Expected true or false for enable_thinking.")
    _json(options)


def _events(response):
    """urllib iterates over byte lines, not HTTP chunks. A blank line ends an SSE event."""
    data = []
    for line in response:
        line = line.rstrip(b"\r\n")
        if line:
            field, _, value = line.partition(b":")
            if field == b"data":
                data.append(value.removeprefix(b" "))
        elif data:
            yield b"\n".join(data).decode("utf-8")
            data.clear()


def _stream(response):
    for event in _events(response):
        if event.strip() == "[DONE]":
            return
        packet = json.loads(event)
        if not isinstance(packet, dict) or "error" in packet:
            raise RuntimeError("Chat request failed.")
        choices = packet.get("choices")
        if not isinstance(choices, list):
            raise RuntimeError("Invalid chat response.")
        if not choices:  # Optional usage event
            continue
        if not all(isinstance(choice, dict) for choice in choices):
            raise RuntimeError("Invalid chat choice.")
        choice = next((item for item in choices if item.get("index", 0) == 0), None)
        if choice is None:
            continue
        delta = choice.get("delta")
        if not isinstance(delta, dict):
            raise RuntimeError("Invalid chat delta.")
        text = delta.get("content")
        if text is not None:
            if not isinstance(text, str):
                raise RuntimeError("Invalid chat content.")
            if text:
                yield text
    raise RuntimeError("Chat stream ended before [DONE].")


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _turn(endpoint, model, prompt, history, options, system, key, *, local=False, emit=True):
    user = {"role": "user", "content": prompt}
    messages = [{"role": "system", "content": system}] if system else []
    messages.extend(history)
    messages.append(user)
    body = {
        "model": model,
        "messages": messages,
        "stream": True,
        "enable_thinking": True,
        **options,
    }
    data = _json(body).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    answer = []
    try:
        req = request.Request(endpoint, data=data, headers=headers)
        send = request.urlopen
        if key:
            req.add_unredirected_header("Authorization", "Bearer " + key)
        if key or local:
            send = request.build_opener(request.ProxyHandler({}), _NoRedirect()).open
        with send(req, timeout=120) as response:
            for text in _stream(response):
                if emit:
                    print(text, end="", flush=True)
                answer.append(text)
    except HTTPError as exc:
        exc.close()
        raise RuntimeError(f"Chat request failed (HTTP {exc.code}).") from None
    except (OSError, HTTPException):
        raise RuntimeError("Chat connection or I/O failed.") from None
    except (ValueError, RecursionError):
        raise RuntimeError("Invalid chat stream or encoding.") from None
    if not answer:
        raise RuntimeError("Chat completed without text.")
    if emit and not answer[-1].endswith("\n"):
        print(flush=True)
    history.extend((user, {"role": "assistant", "content": "".join(answer)}))


def _split(line):
    parts = line.split(maxsplit=1)
    return (parts + ["", ""])[:2]


def _set(arg, options, system):
    key, value = _split(arg)
    if key == "system":
        return value or None
    if key == "parameter":
        key, value = _split(value)
    if not key or not value:
        raise ValueError("Use /set [parameter] KEY VALUE.")
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = value
    except (ValueError, RecursionError):
        raise ValueError("Invalid option value.") from None
    _validate_options({key: parsed})
    options[key] = parsed
    return system


def _show(arg, model, history, options, system):
    if arg in ("", "info", "model"):
        print(model)
    elif arg == "system":
        print(system or "")
    elif arg in ("parameters", "options"):
        print(_json({"enable_thinking": True, **options}))
    elif arg == "history":
        print(_json(history))
    else:
        raise ValueError("Use /show info, system, parameters or history.")


def _callback(fn, *args):
    if fn is None:
        raise ValueError("Command unavailable.")
    try:
        return fn(*args)
    except Exception:
        # Storage and catalog errors can include private paths or response data.
        raise RuntimeError("Command failed.") from None


def _catalog(models):
    ids = _callback(models)
    if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
        raise RuntimeError("Invalid model list.")
    return ids


def _input(operation):
    try:
        return operation()
    except (ValueError, OSError):
        raise RuntimeError("Cannot read chat input.") from None


def _repl(endpoint, model, history, options, system, models, save, key):
    while True:
        print(">>> ", end="", file=sys.stderr, flush=True)
        line = _input(sys.stdin.readline)
        if not line:
            return 0
        line = line.strip()
        if not line:
            continue
        if not line.startswith("/"):
            _turn(endpoint, model, line, history, options, system, key)
            continue
        cmd, arg = _split(line)
        try:
            if cmd in ("/bye", "/exit"):
                return 0
            if cmd in ("/?", "/help"):
                print(_HELP)
            elif cmd == "/clear":
                history.clear()
            elif cmd == "/set":
                system = _set(arg, options, system)
            elif cmd == "/show":
                _show(arg, model, history, options, system)
            elif cmd == "/list":
                for item in _catalog(models):
                    print(item)
            elif cmd == "/load" and arg:
                if models is not None and arg not in _catalog(models):
                    raise ValueError("Unknown model. Use /list.")
                model = arg
                history.clear()
                print(model)
            elif cmd == "/save" and arg:
                _callback(save, arg, model, deepcopy(history), deepcopy(options), system)
                print("Saved.")
            else:
                raise ValueError("Invalid command. Use /help.")
        except (ValueError, RuntimeError) as exc:
            print(str(exc), file=sys.stderr)


def chat(
    url: str,
    model: str,
    prompt: str | None,
    *,
    options=None,
    system=None,
    history=None,
    models=None,
    save=None,
    coordinator=False,
) -> int:
    """Run one request, or a REPL on a terminal with no explicit prompt."""
    endpoint = _endpoint(url)
    key = None
    if coordinator:
        if urlsplit(endpoint).hostname != "127.0.0.1":
            raise ValueError("Remix requires an explicit 127.0.0.1 endpoint")
        key = os.getenv("BINARIUS_COORDINATOR_KEY")
        if not key or not key.strip() or not key.isascii() or not key.isprintable():
            raise ValueError("Set BINARIUS_COORDINATOR_KEY in the environment")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Expected a model ID.")
    if any(x is not None and not isinstance(x, str) for x in (prompt, system)):
        raise ValueError("Expected text input.")
    history = [] if history is None else history
    if not isinstance(history, list) or any(
        not isinstance(msg, dict)
        or msg.get("role") not in ("user", "assistant", "system")
        or not isinstance(msg.get("content"), str)
        for msg in history
    ):
        raise ValueError("Expected a list of text messages.")
    options = {} if options is None else options
    _validate_options(options)
    terminal = sys.stdin is None or _input(sys.stdin.isatty)
    if prompt is None and terminal:
        if sys.stdin is None:
            raise ValueError("Missing chat input.")
        return _repl(endpoint, model, history, options.copy(), system, models, save, key)
    piped = "" if terminal else _input(sys.stdin.read)
    if piped and prompt and not piped.endswith("\n"):
        piped += "\n"
    text = piped + (prompt or "")
    if not text.strip():
        raise ValueError("Missing chat input.")
    _turn(endpoint, model, text, history, options, system, key)
    return 0
