"""Offline contracts for the Python chat client."""

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPResponse
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from binarius_cli.chat import chat

BASE = "http://localhost:8080"
DONE = b"data: [DONE]\r\n\r\n"


class Terminal(io.StringIO):
    def isatty(self):
        return True


def event(**delta):
    payload = {"choices": [{"index": 0, "delta": delta}]}
    return b"data: " + json.dumps(payload, ensure_ascii=False).encode() + b"\n\n"


def reply(content="OK"):
    return io.BytesIO(event(content=content) + DONE)


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.err = io.StringIO()
        opener = patch("urllib.request.urlopen", return_value=reply())
        self.open = opener.start()
        self.addCleanup(opener.stop)
        blocked = patch("socket.getaddrinfo", side_effect=AssertionError("offline"))
        blocked.start()
        self.addCleanup(blocked.stop)

    def run_chat(self, prompt="hello", stdin=None, url=BASE, model="A", **kwargs):
        if stdin is None:
            stdin = io.StringIO()
        with (
            patch.object(sys, "stdin", stdin),
            redirect_stdout(self.out),
            redirect_stderr(self.err),
        ):
            return chat(url, model, prompt, **kwargs)

    def request(self, n=-1):
        return self.open.call_args_list[n].args[0]

    def payload(self, n=-1):
        return json.loads(self.request(n).data)

    def test_request_and_history(self):
        past = [{"role": "user", "content": "two?"}, {"role": "assistant", "content": "2"}]
        history = past.copy()
        opts = {"max_tokens": 20, "temperature": 0}
        self.assertEqual(self.run_chat("más", history=history, system="brief", options=opts), 0)
        req = self.request()
        self.assertEqual(req.full_url, BASE + "/v1/chat/completions")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Accept"), "text/event-stream")
        self.assertEqual(req.get_header("Content-type"), "application/json")
        messages = past + [{"role": "user", "content": "más"}]
        self.assertEqual(
            self.payload(),
            {
                "model": "A",
                "messages": [{"role": "system", "content": "brief"}] + messages,
                "enable_thinking": True,
                "stream": True,
                **opts,
            },
        )
        self.assertEqual(history, messages + [{"role": "assistant", "content": "OK"}])
        self.assertEqual(opts, {"max_tokens": 20, "temperature": 0})
        self.assertEqual(self.out.getvalue(), "OK\n")

    def test_url_forms_and_explicit_thinking_off(self):
        self.open.side_effect = [reply() for _ in range(3)]
        for suffix in ("/", "/v1/", "/v1/chat/completions"):
            self.run_chat(url=BASE + suffix, options={"enable_thinking": False})
            self.assertEqual(self.request().full_url, BASE + "/v1/chat/completions")
            self.assertIs(self.payload()["enable_thinking"], False)

    def test_pipe_and_prompt(self):
        self.run_chat("resumí", stdin=io.StringIO("línea 1\nlínea 2\n"))
        self.assertEqual(self.payload()["messages"][0]["content"], "línea 1\nlínea 2\nresumí")

    def test_pipe_is_one_message_even_for_slash_commands(self):
        self.run_chat(None, stdin=io.StringIO("/exit\nhola\n"))
        self.assertEqual(self.payload()["messages"][0]["content"], "/exit\nhola\n")
        self.assertEqual(self.open.call_count, 1)

    def test_prompt_on_terminal_does_not_read(self):
        terminal = Terminal("unused")
        self.run_chat("hello", stdin=terminal)
        self.assertEqual(terminal.tell(), 0)
        self.assertEqual(self.open.call_count, 1)

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            self.run_chat(None, stdin=io.StringIO(" \n"))
        self.open.assert_not_called()

    def test_output_precedes_next_event(self):
        output = self.out
        flushes = []
        output.flush = lambda: flushes.append(output.getvalue())

        class Stream(io.BytesIO):
            def __iter__(self):
                yield from event(role="assistant").splitlines(True)
                yield from event(reasoning_content="private", content=None).splitlines(True)
                yield from event(content="ñ").splitlines(True)
                if "ñ" not in flushes:
                    raise AssertionError("buffered output")
                yield from event(content=" ☀").splitlines(True)
                yield from b'data: {"choices":[]}\n\n'.splitlines(True)
                yield from DONE.splitlines(True)
                raise AssertionError("read after DONE")

        stream = Stream()
        self.open.return_value = stream
        history = []
        self.run_chat(history=history)
        self.assertTrue(stream.closed)
        self.assertEqual(self.out.getvalue(), "ñ ☀\n")
        self.assertEqual(history[-1]["content"], "ñ ☀")

    def test_chunked_http_splits_utf8_and_event_boundaries(self):
        # Feed the actual stdlib HTTP reader one byte per transfer chunk.
        body = event(content="café ☕") + DONE
        chunks = b"".join(b"1\r\n" + bytes([byte]) + b"\r\n" for byte in body)
        connection = Mock()
        connection.makefile.return_value = io.BufferedReader(
            io.BytesIO(
                b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n" + chunks + b"0\r\n\r\n"
            )
        )
        response = HTTPResponse(connection)
        response.begin()
        self.open.return_value = response
        self.run_chat()
        self.assertTrue(response.closed)
        self.assertEqual(self.out.getvalue(), "café ☕\n")

    def test_sse_fields_multiline_and_crlf(self):
        self.open.return_value = io.BytesIO(
            b': keepalive\r\nevent: message\r\nid: 1\r\ndata:{"choices":\r\n'
            b'data: [{"delta":{"content":"hi\\n"}}]}\r\n\r\n' + DONE
        )
        self.run_chat()
        self.assertEqual(self.out.getvalue(), "hi\n")

    def test_bad_or_truncated_response_is_not_saved(self):
        for data in (
            b"",
            DONE,
            event(content="partial"),
            b"data: SECRET\n\n" + DONE,
            b"data: \xff\n\n",
            b'data: {"error":"SECRET"}\n\n',
            b'data: {"choices":[null]}\n\n',
            event(content=123) + DONE,
            event(content="partial") + b'data: {"error":"SECRET"}\n\n' + DONE,
        ):
            with self.subTest(data=data):
                history = []
                stream = io.BytesIO(data)
                self.open.return_value = stream
                with self.assertRaises(RuntimeError) as error:
                    self.run_chat(history=history)
                self.assertTrue(stream.closed)
                self.assertEqual(history, [])
                self.assertNotIn(
                    "SECRET", str(error.exception) + self.err.getvalue() + self.out.getvalue()
                )

    def test_only_first_choice_reaches_output_and_history(self):
        self.open.return_value = io.BytesIO(
            b'data: {"choices":[{"index":1,"delta":{"content":"other"}}]}\n\n'
            + event(content="first")
            + DONE
        )
        history = []
        self.run_chat(options={"n": 2}, history=history)
        self.assertEqual(self.out.getvalue(), "first\n")
        self.assertEqual(history[-1]["content"], "first")

    def test_input_error_is_sanitized(self):
        for terminal in (True, False):
            with self.subTest(terminal=terminal):
                stdin = Mock()
                stdin.isatty.return_value = terminal
                stdin.read.side_effect = stdin.readline.side_effect = OSError("SECRET")
                with self.assertRaises((OSError, RuntimeError)) as error:
                    self.run_chat(None, stdin)
                self.assertNotIn("SECRET", str(error.exception))
                self.open.assert_not_called()

    def test_repl_invalid_set_does_not_mutate_options(self):
        options = {"temperature": 0.3}
        self.run_chat(
            None,
            Terminal(
                "/set stream false\n/set temperature 0\n"
                "/set enable_thinking false\n/set enable_thinking bad\n"
                "/set system brief\n/set system\nok\n"
            ),
            options=options,
        )
        self.assertEqual(options, {"temperature": 0.3})
        self.assertEqual(self.payload()["temperature"], 0)
        self.assertIs(self.payload()["enable_thinking"], False)
        self.assertIs(self.payload()["stream"], True)
        self.assertEqual(self.payload()["messages"], [{"role": "user", "content": "ok"}])

    def test_network_errors_are_sanitized(self):
        for exc in (
            URLError("SECRET"),
            TimeoutError("SECRET"),
            HTTPError(BASE, 500, "SECRET", {}, io.BytesIO(b"SECRET")),
        ):
            self.open.side_effect = exc
            with self.assertRaises((RuntimeError, OSError)) as error:
                self.run_chat()
            self.assertNotIn("SECRET", str(error.exception) + self.err.getvalue())
            self.assertTrue(error.exception.__suppress_context__)

    def test_invalid_inputs_fail_before_request(self):
        for kwargs in (
            {"url": "file:///SECRET"},
            {"url": "http://SECRET@localhost"},
            {"model": ""},
            {"options": {"stream": False}},
            {"options": {"messages": []}},
            {"options": {"model": "SECRET"}},
            {"options": {"temperature": float("nan")}},
            {"options": {"foo": object()}},
            {"options": {"enable_thinking": "false"}},
            {"history": ["SECRET"]},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError) as error:
                self.run_chat(**kwargs)
            self.assertNotIn("SECRET", str(error.exception))
        self.open.assert_not_called()

    def test_repl_commands_and_saved_snapshot(self):
        models = Mock(return_value=["A", "B"])
        save = Mock()
        self.open.side_effect = [reply("one"), reply("two"), reply("three")]
        terminal = Terminal(
            "/?\n/help\n/list\n/set system Be concise\n/set parameter temperature 0.2\n"
            "/set max_tokens 12\n/show parameters\n/show system\nfirst\nsecond\n"
            "/save copy\n/clear\n/load B\nthird\n/show info\n/bye\nunused\n"
        )
        history = []
        self.assertEqual(
            self.run_chat(None, terminal, history=history, models=models, save=save), 0
        )
        self.assertEqual(terminal.read(), "unused\n")
        models.assert_called()
        self.assertEqual(self.open.call_count, 3)
        self.assertEqual(
            self.payload(1)["messages"][1:],
            [
                {"role": "user", "content": "first"},
                {"role": "assistant", "content": "one"},
                {"role": "user", "content": "second"},
            ],
        )
        save.assert_called_once_with(
            "copy",
            "A",
            self.payload(1)["messages"][1:] + [{"role": "assistant", "content": "two"}],
            {"temperature": 0.2, "max_tokens": 12},
            "Be concise",
        )
        self.assertEqual(self.payload()["model"], "B")
        self.assertEqual(
            self.payload()["messages"],
            [{"role": "system", "content": "Be concise"}, {"role": "user", "content": "third"}],
        )
        self.assertEqual(len(history), 2)
        feedback = self.out.getvalue() + self.err.getvalue()
        for expected in ("/load", "B", "Be concise", "temperature", "12"):
            self.assertIn(expected, feedback)

    def test_coordinator_authorization(self):
        with (
            patch.dict("os.environ", BINARIUS_COORDINATOR_KEY="demo"),
            patch("urllib.request.build_opener") as opener,
        ):
            opener.return_value.open.return_value = reply()
            with self.assertRaises(ValueError):
                self.run_chat(url="https://example.org", coordinator=True)
            opener.assert_not_called()
            self.run_chat(url="http://127.0.0.1:8181", coordinator=True)
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"), "Bearer demo")
            self.run_chat()
            self.assertFalse(self.open.call_args.args[0].has_header("Authorization"))

    def test_clear_and_exit(self):
        history = [{"role": "user", "content": "old"}]
        self.run_chat(None, Terminal("\n/clear\n/exit\nignored\n"), history=history)
        self.assertEqual(history, [])
        self.open.assert_not_called()

    def test_invalid_commands_recover_and_eof_exits(self):
        self.run_chat(None, Terminal("/unknown\n/save\n/list\n/load\n/set\n/show bad\nok\n"))
        self.assertEqual(self.open.call_count, 1)
        self.assertEqual(self.payload()["messages"], [{"role": "user", "content": "ok"}])
        self.assertTrue(self.err.getvalue())

    def test_rejected_load_keeps_model_and_history(self):
        history = [{"role": "user", "content": "old"}]
        self.run_chat(None, Terminal("/load missing\nok\n"), history=history, models=lambda: ["A"])
        self.assertEqual(self.payload()["model"], "A")
        self.assertEqual(self.payload()["messages"][0]["content"], "old")

    def test_failed_callbacks_do_not_leak_details(self):
        fail = Mock(side_effect=OSError("SECRET"))
        self.run_chat(None, Terminal("/save name\n/list\n/exit\n"), save=fail, models=fail)
        self.assertEqual(fail.call_count, 2)
        self.assertNotIn("SECRET", self.err.getvalue() + self.out.getvalue())
        self.open.assert_not_called()
