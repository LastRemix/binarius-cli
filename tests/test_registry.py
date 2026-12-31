"""Registry contract tests. No server, credentials or model files required."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from binarius_cli import registry

GGUF = b"GGUF" + b"x" * (1024 * 1024 + 7)
NATIVE = b"NINFER\0\3test"
DIGEST = "sha256:" + hashlib.sha256(GGUF).hexdigest()
LAYER = {"mediaType": "application/vnd.ollama.image.model", "size": len(GGUF), "digest": DIGEST}
MISSING = (404, {"error": "model 'team/test:v1' not found"})
OK = (200, {"status": "success"})
SECRET = "do-not-show"


def response(data, status=200):
    stream = io.BytesIO(data if isinstance(data, bytes) else json.dumps(data).encode())
    stream.status = status
    return stream


class RegistryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"
        self.file = self.root / "café 月.gguf"
        self.file.write_bytes(GGUF)
        self.hub = MagicMock()
        self.hub.hf_hub_download.return_value = str(self.file)
        self.enter(patch.dict(sys.modules, {"huggingface_hub": self.hub}))
        self.enter(patch("socket.socket.connect", side_effect=AssertionError("offline")))
        self.open = self.enter(patch("urllib.request.OpenerDirector.open"))
        self.conn = self.enter(patch("http.client.HTTPConnection"))
        self.sent = []
        self.conn.return_value.request.side_effect = self.record

    def enter(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def record(self, method, path, body, headers):
        if hasattr(body, "read"):
            body = body.read()
            self.assertEqual(int(headers["Content-Length"]), len(body))
        else:
            body = json.loads(body)
        self.sent.append((method, path, body))

    def replies(self, *items):
        self.conn.return_value.getresponse.side_effect = [
            response(data, code) for code, data in items
        ]

    def remote(self, layers, blob=GGUF):
        self.open.reset_mock()
        self.open.side_effect = [response({"schemaVersion": 2, "layers": layers}), response(blob)]

    def test_hub_nested_path_revision_and_native(self):
        self.file.write_bytes(NATIVE)
        path = registry.pull("hf://org/repo@v2/sub/m.binarius", self.out)
        self.assertEqual(path, self.out / "m.binarius")
        self.assertEqual(path.read_bytes(), NATIVE)
        self.hub.hf_hub_download.assert_called_once_with(
            repo_id="org/repo", filename="sub/m.binarius", revision="v2"
        )
        self.assertFalse(self.hub.HfApi.called)

    def test_hub_upload_single_file_existing_repo(self):
        for ext, data in ((".gguf", GGUF), (".binarius", NATIVE)):
            with self.subTest(ext=ext):
                path = self.file.with_suffix(ext)
                path.write_bytes(data)
                api = self.hub.HfApi.return_value
                api.reset_mock()
                self.assertIsNone(registry.push(path, "hf://org/repo@dev/f/a" + ext))
                api.upload_file.assert_called_once_with(
                    repo_id="org/repo",
                    revision="dev",
                    path_in_repo="f/a" + ext,
                    path_or_fileobj=str(path),
                )
                api.create_repo.assert_not_called()
                self.hub.create_repo.assert_not_called()

    def test_hub_default_revision(self):
        path = registry.pull("hf://org/repo/m.gguf", self.out)
        self.assertEqual(path.read_bytes(), GGUF)
        self.assertIsNone(self.hub.hf_hub_download.call_args.kwargs["revision"])

    def test_missing_dependency(self):
        with patch.dict(sys.modules, {"huggingface_hub": None}):
            with self.assertRaisesRegex(RuntimeError, "huggingface_hub"):
                registry.pull("hf://org/repo/m.gguf", self.out)

    def test_no_leaked_provider_errors(self):
        self.hub.hf_hub_download.side_effect = Exception(SECRET)
        self.hub.HfApi.return_value.upload_file.side_effect = Exception(SECRET)
        self.open.side_effect = OSError(SECRET)
        self.conn.return_value.request.side_effect = OSError(SECRET)
        for ref in ("hf://org/repo/m.gguf", "ollama://team/m"):
            for fn, args in ((registry.pull, (ref, self.out)), (registry.push, (self.file, ref))):
                with self.subTest(ref=ref, fn=fn):
                    with self.assertRaises(RuntimeError) as error:
                        fn(*args)
                    self.assertNotIn(SECRET, str(error.exception))
        self.assertFalse(list(self.out.glob("*")))

    def test_invalid_refs_never_start_io(self):
        for ref in (
            "",
            "m.gguf",
            "https://example.org/a.gguf",
            "hf://org/repo",
            "hf://org/repo@/a.gguf",
            "hf://org/repo/a.zip",
            "hf://org/repo/../a.gguf",
            "hf://org/repo//a.gguf",
            "hf://org/repo/a.gguf?token=" + SECRET,
            "hf://org/repo/CON.gguf",
            "hf://org/repo/C:\\a.gguf",
            "hf://org/repo/%2e%2e/a.gguf",
            "ollama://",
            "ollama://a/b/c",
            "ollama://../m",
            "ollama://m:tag:extra",
            "ollama://a:11434/m",
            "ollama://m:",
            "ollama://m@host",
            "ollama://m\n",
            "ollama://m?key=" + SECRET,
        ):
            with self.subTest(ref=ref):
                with self.assertRaises(ValueError) as error:
                    registry.pull(ref, self.out)
                self.assertNotIn(SECRET, str(error.exception))
                with self.assertRaises(ValueError):
                    registry.push(self.file, ref)
        self.assertFalse(self.hub.mock_calls)
        self.open.assert_not_called()
        self.conn.assert_not_called()

    def test_reject_wrong_formats_before_upload(self):
        for ext, data, target in (
            (".binarius", NATIVE, "ollama://m"),
            (".binarius", b"NINFER\0\2", "hf://a/b/test.binarius"),
            (".gguf", NATIVE, "hf://a/b/test.gguf"),
            (".gguf", GGUF, "hf://a/b/test.binarius"),
            (".gguf", b"GGUX", "ollama://m"),
            (".zip", GGUF, "ollama://m"),
        ):
            with self.subTest(ext=ext, target=target):
                path = self.file.with_suffix(ext)
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    registry.push(path, target)
        self.assertFalse(self.hub.mock_calls)
        self.conn.assert_not_called()

    def test_hub_bad_header_leaves_no_output(self):
        self.file.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            registry.pull("hf://a/b/test.gguf", self.out)
        self.assertFalse(list(self.out.glob("*")))

    def test_never_replace_file_even_if_created_mid_download(self):
        self.out.mkdir()
        dest = self.out / "m.gguf"

        def download(**kwargs):
            dest.write_bytes(b"existing")
            return str(self.file)

        self.hub.hf_hub_download.side_effect = download
        with self.assertRaises(OSError):
            registry.pull("hf://a/b/m.gguf", self.out)
        self.assertEqual(dest.read_bytes(), b"existing")
        self.assertEqual(list(self.out.iterdir()), [dest])

    def test_ollama_pull_default_and_qualified(self):
        for i, (ref, name, tag) in enumerate(
            (("m", "library/m", "latest"), ("team/m:7b", "team/m", "7b"))
        ):
            with self.subTest(ref=ref):
                self.remote([{"mediaType": "application/vnd.ollama.image.template"}, LAYER])
                path = registry.pull("ollama://" + ref, self.out / str(i))
                self.assertEqual(path.read_bytes(), GGUF)
                self.assertEqual(path.suffix, ".gguf")
                self.assertNotIn(":", path.name)
                base = "https://registry.ollama.ai/v2/" + name
                self.assertEqual(
                    [call.args[0].full_url for call in self.open.call_args_list],
                    [base + "/manifests/" + tag, base + "/blobs/" + DIGEST],
                )
                self.conn.assert_not_called()

    def test_ollama_refuse_ambiguous_or_invalid_layers(self):
        for layers in (
            [],
            [LAYER, LAYER],
            [LAYER, {"mediaType": "application/vnd.ollama.image.adapter"}],
            [dict(LAYER, size=0)],
            [dict(LAYER, size=True)],
            [dict(LAYER, digest="sha256:../file")],
            [None],
        ):
            with self.subTest(layers=layers):
                self.remote(layers)
                with self.assertRaises(ValueError):
                    registry.pull("ollama://m", self.out)
                self.assertEqual(self.open.call_count, 1)

    def test_ollama_refuse_corruption_and_cleanup(self):
        for data in (GGUF[:-1], GGUF + b"x", GGUF[:-1] + b"y", b"FAKE" + GGUF[4:]):
            with self.subTest(length=len(data)):
                layer = LAYER
                if data.startswith(b"FAKE"):
                    layer = dict(LAYER, digest="sha256:" + hashlib.sha256(data).hexdigest())
                self.remote([layer], data)
                with self.assertRaises(ValueError):
                    registry.pull("ollama://m", self.out)
                self.assertFalse(list(self.out.glob("*")))

    def test_ollama_push_loopback_and_digest(self):
        self.replies(MISSING, (201, b""), MISSING, OK, OK)
        self.assertIsNone(registry.push(self.file, "ollama://team/test:v1"))
        for call in self.conn.call_args_list:
            self.assertEqual(call.args[:2], ("127.0.0.1", 11434))
        model = {"model": "team/test:v1"}
        self.assertEqual(
            self.sent,
            [
                ("POST", "/api/show", model),
                ("POST", "/api/blobs/" + DIGEST, GGUF),
                ("POST", "/api/show", model),
                ("POST", "/api/create", dict(model, files={"model.gguf": DIGEST}, stream=False)),
                ("POST", "/api/push", dict(model, stream=False)),
            ],
        )
        self.open.assert_not_called()

    def test_ollama_stop_on_collision_error_or_missing_success(self):
        for replies in (
            [(200, {})],
            [(404, b"not an API")],
            [(500, {"error": SECRET})],
            [MISSING, (400, b"invalid")],
            [MISSING, (201, b""), (200, {})],
            [MISSING, (201, b""), MISSING, (200, {"error": SECRET})],
            [MISSING, (201, b""), MISSING, (200, {"status": "pending"})],
            [MISSING, (201, b""), MISSING, OK, (401, {"error": SECRET})],
        ):
            with self.subTest(count=len(replies)):
                self.sent.clear()
                self.replies(*replies)
                with self.assertRaises(RuntimeError) as err:
                    registry.push(self.file, "ollama://team/test:v1")
                self.assertNotIn(SECRET, str(err.exception))
                self.assertEqual(len(self.sent), len(replies))

    def test_missing_blob_or_route_does_not_imply_missing_model(self):
        for msg in ("route not found", "blob not found", "model 'unrelated:v1' not found"):
            with self.subTest(msg=msg):
                self.sent.clear()
                self.replies((404, {"error": msg}))
                with self.assertRaises(RuntimeError):
                    registry.push(self.file, "ollama://team/test:v1")
                self.assertEqual([p for _, p, _ in self.sent], ["/api/show"])

    def test_ollama_push_defaults(self):
        absent = (404, {"error": "model 'library/sample:latest' not found"})
        self.replies(absent, (201, b""), absent, OK, OK)
        registry.push(self.file, "ollama://sample")
        self.assertEqual(self.sent[-1][2], {"model": "library/sample:latest", "stream": False})

    def test_reject_malformed_or_partial_manifest(self):
        for data in (
            b"bad json",
            [],
            {"schemaVersion": 1, "layers": [LAYER]},
            {"schemaVersion": 2, "layers": [LAYER, {"mediaType": "other"}]},
        ):
            with self.subTest(data=data):
                self.open.reset_mock()
                self.open.side_effect = [response(data)]
                with self.assertRaises((RuntimeError, ValueError)):
                    registry.pull("ollama://m", self.out)
                self.assertEqual(self.open.call_count, 1)

    def test_network_interruption_leaves_no_partial_file(self):
        blob = MagicMock()
        blob.__enter__.return_value.read.side_effect = [b"GGUF", OSError(SECRET)]
        self.open.side_effect = [response({"schemaVersion": 2, "layers": [LAYER]}), blob]
        with self.assertRaises(RuntimeError) as err:
            registry.pull("ollama://m", self.out)
        self.assertNotIn(SECRET, str(err.exception))
        self.assertFalse(list(self.out.glob("*")))

    def test_refuse_http_redirect(self):
        handler = registry._HTTPSRedirect()
        with self.assertRaises(RuntimeError):
            handler.redirect_request(None, None, 302, "", {}, "http://example.org/blob")

    def test_existing_output_blocks_network(self):
        self.out.mkdir()
        dest = self.out / "library-test-latest.gguf"
        dest.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            registry.pull("ollama://test", self.out)
        self.assertEqual(dest.read_bytes(), b"original")
        self.open.assert_not_called()
