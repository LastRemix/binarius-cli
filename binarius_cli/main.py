"""Command surface for the standalone Binarius client."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, registry, runtime
from .chat import chat
from .store import Store, _model, _name

BIN = Path(__file__).resolve().parents[1]
CATALOG = {
    "qwen4": {
        "repo": "lastremix/Qwen4-35B-A3B-binarius",
        "revision": "c4c8f9eb826ddcd72df18547664fda0158388f8a",
        "files": {"Qwen4-35B-A3B.binarius": 35599101952},
    },
    "glm-6000": {
        "repo": "lastremix/GLM-5.3-Flash-binarius-RTX-PRO-6000",
        "revision": "36a4d3d0fc5e6a41053a10d6517b1a9f580cefca",
        "files": {
            "GLM-5.3-Flash-binarius-RTX-PRO-6000.binarius": 32000000000,
            "GLM-5.3-Flash-binarius-RTX-PRO-6000.binarius.part-0001": 32000000000,
            "GLM-5.3-Flash-binarius-RTX-PRO-6000.binarius.part-0002": 32000000000,
            "GLM-5.3-Flash-binarius-RTX-PRO-6000.binarius.part-0003": 28946931712,
        },
    },
    "glm-5090": {
        "repo": "lastremix/GLM-5.3-Flash-binarius-1x5090",
        "revision": "7a86455667df0f0dedf3fcee3d0a287c5e31c685",
        "files": {
            "GLM-5.3-Flash-binarius-1x5090.binarius": 32000000000,
            "GLM-5.3-Flash-binarius-1x5090.binarius.part-0001": 32000000000,
            "GLM-5.3-Flash-binarius-1x5090.binarius.part-0002": 21990227968,
        },
    },
}


def tool(name):
    exe = BIN / ("binarius-" + name + (".exe" if os.name == "nt" else ""))
    if not exe.is_file() or not os.access(exe, os.X_OK):
        raise ValueError(f"{exe.name} is required beside binarius")
    return str(exe)


def bundle(alias, directory):
    item = CATALOG[alias]
    local = directory / item["revision"]
    local.mkdir(parents=True, exist_ok=True)
    needed = sum(
        size
        for name, size in item["files"].items()
        if not (local / name).is_file() or (local / name).stat().st_size != size
    )
    if needed and shutil.disk_usage(local).free < needed:
        raise ValueError(f"Not enough free space for this model ({needed:,} bytes required)")
    hub = registry._hub()
    for name, size in item["files"].items():
        with registry._provider("Catalog download failed. Check storage and Hub access"):
            path = Path(
                hub.hf_hub_download(
                    repo_id=item["repo"],
                    filename=name,
                    revision=item["revision"],
                    local_dir=str(local),
                )
            )
        if path.absolute() != (local / name).absolute() or path.stat().st_size != size:
            raise ValueError(f"Missing or incomplete part: {name}")
    path = local / next(iter(item["files"]))
    _model(path)
    return path


def slug(filename):
    return re.sub("[^a-zA-Z0-9_-]+", "-", Path(filename).stem).strip("_-")


SPLIT = re.compile(r"(.+)-(\d{5})-of-(\d{5})\.gguf")


def split_gguf(source, directory):
    """Read each shard at one Hub revision and keep the original adjacent names."""
    repo, revision, filename = registry._hf_ref(source)
    stem, index, count = SPLIT.fullmatch(filename).groups()
    if index != "00001" or not 1 < int(count) <= 1024:
        raise ValueError("Use the first part of a split GGUF (2..1024 files)")
    hub = registry._hub()
    if not revision or not re.fullmatch("[0-9a-f]{40}", revision):
        with registry._provider("Cannot resolve Hub revision"):
            revision = hub.HfApi().model_info(repo_id=repo, revision=revision).sha
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a pinned Hub revision")
    local = directory / revision
    local.mkdir(mode=0o700, parents=True, exist_ok=True)
    for i in range(1, int(count) + 1):
        part = f"{stem}-{i:05d}-of-{count}.gguf"
        with registry._provider("Cannot download GGUF part"):
            received = Path(
                hub.hf_hub_download(
                    repo_id=repo, filename=part, revision=revision, local_dir=str(local)
                )
            )
        if received.absolute() != (local / part).absolute():
            raise ValueError("Unexpected GGUF path")
        _model(received)
    return slug(stem + ".gguf"), local / filename


def pull(source, directory):
    for alias, entry in CATALOG.items():
        if source in (alias, entry["repo"]):
            return alias, bundle(alias, directory)
    if source.startswith("hf://") and SPLIT.fullmatch(source):
        return split_gguf(source, directory)
    if source.startswith(("ollama://", "hf://")):
        directory.mkdir(parents=True, exist_ok=True)
        path = registry.pull(source, directory)
        return slug(path), path
    path = Path(source).expanduser()
    if path.is_file() or source.endswith((".gguf", ".binarius")):
        return slug(path), Path(_model(path))
    if path.is_absolute() or source.startswith((".", "~")) or path.is_dir():
        raise ValueError("Expected a local model file")
    _name(source)
    directory.mkdir(parents=True, exist_ok=True)
    return source, registry.pull("ollama://" + source, directory)


def resolve(store, name):
    if Path(name).suffix in (".gguf", ".binarius") and Path(name).is_file():
        return dict(name=slug(name), path=_model(Path(name)), options={})
    return store.get(name)


def download(args, store, directory):
    if args.alias:
        _name(args.alias)
    if args.convert:
        if (
            args.source.endswith(".binarius")
            or args.source in CATALOG
            or any(x["repo"] == args.source for x in CATALOG.values())
        ):
            raise ValueError("Already a native model. Use pull without --convert")
        dst = Path(args.convert).absolute()
        if dst.suffix != ".binarius" or dst.exists() or dst.is_symlink():
            raise ValueError("Choose a new .binarius destination")
        if not dst.parent.is_dir():
            raise ValueError("Missing destination directory")
        tool("convert")
        launcher = tool("inferer")
    name, path = pull(args.source, directory)
    if args.convert:
        if path.suffix != ".gguf":
            raise ValueError("Conversion requires GGUF input")
        subprocess.run([launcher, "convert", str(path), str(dst)], check=True)
        path = Path(_model(dst))
        name = slug(dst)
    store.create(args.alias or name, path)
    print(args.alias or name, path)


def export(path, target):
    if SPLIT.fullmatch(path.name) or Path(str(path) + ".part-0001").exists():
        raise ValueError("Push requires a single-file model")
    if target.startswith(("hf://", "ollama://")):
        registry.push(path, target)
    elif target.endswith((".gguf", ".binarius")):
        if Path(target).suffix != path.suffix:
            raise ValueError("Use fetch for format conversion")
        with path.open("rb") as src, Path(target).open("xb") as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
    else:
        raise ValueError("Specify hf://, ollama:// or an output file")


def show(entry, key):
    options = entry["options"]
    if key == "modelfile":
        print("FROM", entry["path"])
        for k, v in options.items():
            if k == "messages":
                for msg in v:
                    print("MESSAGE", msg["role"], msg["content"])
            elif k in ("template", "system"):
                print(k.upper(), '"""' + v + '"""')
            else:
                for item in v if isinstance(v, list) else [v]:
                    print("PARAMETER", k, item)
    elif key in ("template", "system"):
        print(options.get(key, ""))
    else:
        print(json.dumps(options if key else entry, ensure_ascii=False, indent=2))


def serve_args(args, entry):
    name = args.model_id or entry["name"]
    if not name.strip():
        raise ValueError("Provide a non-empty --model-id")
    argv = [
        tool("serve"),
        entry["path"],
        "--host",
        "127.0.0.1",
        "--port",
        str(args.port),
        "--model-id",
        name,
    ]
    if args.cmd in ("looped", "uncensor", "abliterate"):
        argv.append("--no-prefix-reuse")
    if args.cmd == "looped":
        if not re.fullmatch(r"\d+:\d+:[1-9]\d*", args.range):
            raise ValueError("Expected FIRST:LAST:TURNS")
        argv.extend(["--looped", args.range])
    if args.cmd in ("uncensor", "abliterate", "nitro", "volt"):
        aux = Path(args.file).resolve(strict=True)
        if not aux.is_file():
            raise ValueError("Expected a regular direction or draft file")
        path = str(aux)
        if args.cmd in ("nitro", "volt"):
            argv.extend(
                [
                    "--spec",
                    "dflash2",
                    "--draft-model",
                    path,
                    "--draft-tokens",
                    "auto",
                    "--nitro",
                    str(args.nitro),
                ]
            )
        else:
            argv.extend(["--abliterate", path])
    return name, argv


def serve(args, store, root):
    if args.cmd == "flow":
        if not args.model.startswith("hf://"):
            raise ValueError("Flow requires an hf:// source")
        registry._hf_ref(args.model)
        entry = dict(name=slug(args.model), path=args.model)
    else:
        if not args.model:
            items = store.list()
            if len(items) != 1:
                raise ValueError("Choose a model: binarius serve MODEL")
            args.model = items[0]["name"]
        entry = resolve(store, args.model)
    name, argv = serve_args(args, entry)
    with runtime.server(root, argv, name, args.port) as (child, stopping):
        code = child.wait()
        return 0 if stopping.exists() else code


def interact(args, store, root):
    options = {}
    local = None
    url = args.url
    if args.cmd == "remix":
        model = "remix-route" if args.route else "remix"
        url = url or "http://127.0.0.1:8181"
    else:
        model = args.model
    if not url:
        if any(item["name"] == model for item in store.list()) or Path(model).is_file():
            local = resolve(store, model)
            options = dict(local["options"])
            model = local["name"]
        for _, info in runtime.running(root):
            if model in info["ids"]:
                url = "http://127.0.0.1:" + str(info["port"])
                break
        if not url and not local:
            if model in CATALOG or model.startswith(("hf://", "ollama://")):
                model, path = pull(model, root / "models")
                store.create(model, path)
                local = store.get(model)
            else:
                raise ValueError("Unknown model. Use binarius pull MODEL first or specify --url")
    system = options.pop("system", None)
    history = options.pop("messages", [])
    if options.pop("template", None):
        raise ValueError("Custom templates require engine support. Use SYSTEM or MESSAGE")
    if "num_predict" in options:
        options["max_tokens"] = options.pop("num_predict")
    for key in ("temperature", "max_tokens", "enable_thinking"):
        if getattr(args, key) is not None:
            options[key] = getattr(args, key)

    def save(name, active, messages, settings, system_message):
        if not local or active != local["name"]:
            raise ValueError("Save requires the original local model")
        stored = dict(settings, messages=messages)
        if system_message:
            stored["system"] = system_message
        store.create(name, Path(local["path"]), options=stored)

    def talk(base, ids):
        return chat(
            base,
            model,
            " ".join(args.prompt) if args.prompt else None,
            system=system,
            options=options,
            history=history,
            models=lambda: ids,
            save=save,
            coordinator=args.cmd == "remix",
        )

    if url:
        ids = [model]
        for _, info in runtime.running(root):
            if url == "http://127.0.0.1:" + str(info["port"]):
                ids = info["ids"]
        return talk(url, ids)
    port = runtime.free_port()
    argv = [
        tool("serve"),
        local["path"],
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--model-id",
        model,
    ]
    with runtime.server(root, argv, model, port, temporary=True):
        return talk("http://127.0.0.1:" + str(port), [model])


def port_number(text):
    value = int(text)
    if not 1 <= value <= 65535:
        raise argparse.ArgumentTypeError("Port must be 1..65535")
    return value


def parser():
    p = argparse.ArgumentParser(
        prog="binarius", description="Manage local models and run Binarius Inferer."
    )
    p.add_argument("-v", "--version", action="version", version="%(prog)s " + __version__)
    commands = p.add_subparsers(dest="cmd", metavar="COMMAND")

    def add(cmd, help, aliases=()):
        return commands.add_parser(cmd, aliases=aliases, help=help, description=help)

    add("help", "Show help for a command").add_argument("topic", nargs="?")
    add("completion", "Generate shell completions").add_argument(
        "shell", choices=["bash", "zsh", "fish", "powershell"]
    )
    from . import infinity
    infinity.configure(add("infinity", "Plan, approve, resume and review a local text task"))
    wipe = add("self-destruct", "Erase all CLI aliases and saved chats. Keeps model files.")
    wipe.allow_abbrev = False
    wipe.add_argument("--dry-run", action="store_true", help="Preview only. No confirmation or deletion.")
    add("catalog", "List pinned LastRemix models")
    add("list", "List local aliases", ["ls"])
    add("ps", "List ready servers owned by this client")
    add("stop", "Stop a managed server").add_argument("model")
    c = add("create", "Create an alias from a Modelfile")
    c.add_argument("name")
    c.add_argument("-f", "--file", default="Modelfile", type=Path)
    c = add("show", "Inspect a local alias")
    c.add_argument("model")
    g = c.add_mutually_exclusive_group()
    for key in ("parameters", "system", "template", "modelfile"):
        g.add_argument("--" + key, action="store_const", dest="key", const=key)
    c = add("cp", "Copy an alias")
    c.add_argument("source")
    c.add_argument("target")
    add("rm", "Remove aliases, keeping weights").add_argument("names", nargs="+")
    c = add("push", "Export to a new file or explicit remote destination")
    c.add_argument("model")
    c.add_argument("target", nargs="?", help="File, hf:// or ollama:// destination")
    for cmd in ("pull", "fetch"):
        c = add(
            cmd, "Download and convert GGUF" if cmd == "fetch" else "Download or register weights"
        )
        c.add_argument("source")
        c.add_argument("--as", dest="alias")
        if cmd == "fetch":
            c.add_argument("convert", metavar="OUT.binarius")
        else:
            c.add_argument("--convert", metavar="OUT.binarius")
    for cmd, desc in [("run", "Chat with a model"), ("remix", "Chat through Ressonance")]:
        c = add(cmd, desc)
        if cmd == "run":
            c.add_argument("model")
        else:
            c.add_argument("--route", action="store_true")
        c.add_argument("prompt", nargs="*")
        c.add_argument("--url", help="Existing server base URL")
        c.add_argument("--max-tokens", type=int)
        c.add_argument("--temperature", type=float)
        c.add_argument("--no-thinking", dest="enable_thinking", action="store_false", default=None)
    for cmd, desc, aliases in [
        ("serve", "Start a local server", ["start"]),
        ("flow", "Serve an hf:// source on demand", []),
        ("looped", "Serve a looped variant", []),
        ("uncensor", "Serve an additional variant with a direction file", ["abliterate"]),
        ("nitro", "Serve with a DFlash2 draft", ["volt"]),
    ]:
        c = add(cmd, desc, aliases)
        if cmd == "serve":
            c.add_argument("model", nargs="?", default=os.getenv("BINARIUS_MODEL"))
        else:
            c.add_argument("model")
        c.add_argument("--port", type=port_number, default=8080)
        c.add_argument("--model-id")
        if cmd == "looped":
            c.add_argument("range", metavar="FIRST:LAST:TURNS")
        if cmd in ("uncensor", "nitro"):
            c.add_argument("file", metavar="DRAFT" if cmd == "nitro" else "DIRECTION")
        if cmd == "nitro":
            c.add_argument("--nitro", type=int, choices=range(8), default=4)
    for cmd in ("constellation", "ressonance"):
        add(cmd, "Start the " + cmd + " coordinator").add_argument("config", type=Path)
    for cmd in ("native", "translate", "convert", "perplexity"):
        add(cmd, "Forward to the " + cmd + " tool").add_argument(
            "arguments", nargs=argparse.REMAINDER
        )
    return p, commands.choices


def main():
    p, choices = parser()
    args = p.parse_args()
    c = args.cmd
    configured = os.getenv("BINARIUS_HOME")
    root = Path(configured).expanduser().absolute() if configured else Path.home() / ".binarius"
    store = Store(root)
    if c in (None, "help"):
        if c and args.topic:
            if args.topic not in choices:
                p.error("unknown command")
            choices[args.topic].print_help()
        else:
            p.print_help()
    elif c == "infinity":
        from .infinity import run
        return run(args)
    elif c == "self-destruct":
        if "BINARIUS_HOME" in os.environ and (
            not os.environ["BINARIUS_HOME"] or not Path(os.environ["BINARIUS_HOME"]).expanduser().is_absolute()
        ):
            raise ValueError("Use an absolute BINARIUS_HOME for self-destruct")
        from .wipe import wipe_aliases
        wipe_aliases(store, dry_run=args.dry_run)
    elif c == "completion":
        names = " ".join(choices)
        print(
            {
                "bash": f"complete -W '{names}' binarius",
                "zsh": f"compctl -k '({names})' binarius",
                "fish": f"complete -c binarius -f -a '{names}'",
                "powershell": "Register-ArgumentCompleter -Native -CommandName binarius -ScriptBlock { '"
                + names
                + "'.Split(' ') }",
            }[args.shell]
        )
    elif c == "catalog":
        for name, item in CATALOG.items():
            print(name, item["repo"], len(item["files"]), sum(item["files"].values()))
    elif c in ("list", "ls"):
        for item in store.list():
            print(item["name"], item["path"], sep="\t")
    elif c == "create":
        store.create_file(args.name, args.file)
    elif c == "cp":
        store.copy(args.source, args.target)
    elif c == "rm":
        store.remove(args.names)
    elif c == "show":
        show(resolve(store, args.model), args.key)
    elif c in ("pull", "fetch"):
        download(args, store, root / "models")
    elif c == "push":
        target = args.target
        if target is None:
            if "/" not in args.model or Path(args.model).is_file():
                raise ValueError("Specify a destination or a namespaced alias")
            target = "ollama://" + _name(args.model)
            path = store.get(args.model)["path"]
        else:
            path = resolve(store, args.model)["path"]
        export(Path(path), target)
    elif c == "ps":
        for _, info in runtime.running(root):
            print(info["pid"], info["port"], *info["ids"])
    elif c == "stop":
        runtime.stop(root, args.model)
    elif c in ("run", "remix"):
        return interact(args, store, root)
    elif c in ("constellation", "ressonance"):
        if not os.getenv("BINARIUS_COORDINATOR_KEY", "").strip():
            raise ValueError("Set BINARIUS_COORDINATOR_KEY in the environment")
        config = args.config.resolve(strict=True)
        if not config.is_file():
            raise ValueError("Expected a regular coordinator configuration file")
        try:
            with config.open(encoding="utf-8-sig") as stream:
                json.load(stream)
        except (ValueError, RecursionError):
            raise ValueError("Invalid coordinator JSON configuration") from None
        return subprocess.call([tool("serve"), "--" + c, str(config)])
    elif c in ("native", "translate", "convert", "perplexity"):
        return subprocess.call(
            ([tool("perplexity")] if c == "perplexity" else [tool("inferer"), c]) + args.arguments
        )
    else:
        return serve(args, store, root)
    return 0


def entry():
    try:
        return main()
    except KeyboardInterrupt:
        return 130
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print("binarius:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(entry())
