import json
import base64
import shutil
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api_relay import (
    ApiRelayHandler,
    apply_model_request_settings,
    convert_request_payload,
    convert_response_payload,
    normalize_config,
    normalize_minimax_thinking,
    parse_curl_response,
    target_url_for,
)


class UpstreamHandler(BaseHTTPRequestHandler):
    received = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        UpstreamHandler.received = {
            "path": self.path,
            "authorization": self.headers.get("Authorization"),
            "x_api_key": self.headers.get("x-api-key"),
            "anthropic_version": self.headers.get("anthropic-version"),
            "headers": {name.lower(): value for name, value in self.headers.items()},
            "payload": json.loads(body.decode("utf-8")),
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if self.path.endswith("/messages"):
            response = {"ok": True, "usage": {"input_tokens": 11, "output_tokens": 7, "cache_creation_input_tokens": 2, "cache_read_input_tokens": 4}}
        else:
            response = {"ok": True, "usage": {"prompt_tokens": 13, "completion_tokens": 5, "total_tokens": 18, "prompt_tokens_details": {"cached_tokens": 3}}}
        self.wfile.write(json.dumps(response).encode("utf-8"))

    def log_message(self, *_):
        pass


class ConversionUpstreamHandler(BaseHTTPRequestHandler):
    received = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        ConversionUpstreamHandler.received = {
            "path": self.path,
            "authorization": self.headers.get("Authorization"),
            "x_api_key": self.headers.get("x-api-key"),
            "payload": json.loads(body.decode("utf-8")),
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if self.path.endswith("/messages"):
            response = {
                "id": "msg-test",
                "type": "message",
                "role": "assistant",
                "model": "claude-real",
                "content": [{"type": "text", "text": "anthropic text"}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 11, "output_tokens": 7},
            }
        elif self.path.endswith("/responses"):
            response = {
                "id": "resp-test",
                "object": "response",
                "status": "completed",
                "model": "openai-real",
                "output": [{
                    "id": "msg-test",
                    "type": "message",
                    "status": "completed",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "responses text", "annotations": []}],
                }],
                "output_text": "responses text",
                "usage": {"input_tokens": 13, "output_tokens": 5, "total_tokens": 18},
            }
        else:
            response = {
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "model": "openai-real",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "openai text"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 13, "completion_tokens": 5, "total_tokens": 18},
            }
        self.wfile.write(json.dumps(response).encode("utf-8"))

    def log_message(self, *_):
        pass


class ToolCallUpstreamHandler(BaseHTTPRequestHandler):
    """An OpenAI-compatible upstream that validates tool-call request structure
    and returns a tool-call response, mirroring how Kimi/Moonshot reject invalid
    part types and empty content."""
    received = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        payload = json.loads(body.decode("utf-8"))
        ToolCallUpstreamHandler.received = {
            "path": self.path,
            "payload": payload,
        }
        # Reject empty-content user messages and unrecognized part types, the
        # way Moonshot rejected the original codex request. Anthropic's own
        # part types (tool_use/tool_result) are valid on the /messages path.
        valid_part_types = {"text", "image_url", "tool_use", "tool_result"} if self.path.endswith("/messages") else {"text", "image_url"}
        for index, message in enumerate(payload.get("messages", [])):
            content = message.get("content")
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") not in valid_part_types:
                        self.send_response(400)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(json.dumps({"error": {"message": "invalid part type: %s" % part.get("type"), "type": "invalid_request_error"}}).encode("utf-8"))
                        return
            if message.get("role") == "user" and content == "":
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": {"message": "messages[%d]: content cannot be empty" % index, "type": "invalid_request_error"}}).encode("utf-8"))
                return

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if self.path.endswith("/messages"):
            response = {
                "id": "msg-tool",
                "type": "message",
                "role": "assistant",
                "model": payload.get("model"),
                "content": [{"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}],
                "stop_reason": "tool_use",
                "usage": {"input_tokens": 11, "output_tokens": 7},
            }
        elif self.path.endswith("/responses"):
            response = {
                "id": "resp-tool",
                "object": "response",
                "status": "completed",
                "model": payload.get("model"),
                "output": [{"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}", "status": "completed"}],
                "usage": {"input_tokens": 11, "output_tokens": 7, "total_tokens": 18},
            }
        else:
            response = {
                "id": "chatcmpl-tool",
                "object": "chat.completion",
                "model": payload.get("model"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}]}, "finish_reason": "tool_calls"}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
            }
        self.wfile.write(json.dumps(response).encode("utf-8"))

    def log_message(self, *_):
        pass


class StreamingUpstreamHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b"data: first\n\n")
        self.wfile.flush()
        time.sleep(1.0)
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def log_message(self, *_):
        pass


class ChatSSEUpstreamHandler(BaseHTTPRequestHandler):
    """An OpenAI-compatible upstream that streams Chat Completions SSE chunks,
    including text deltas, a tool call split across chunks, and usage."""
    received = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        payload = json.loads(body.decode("utf-8"))
        ChatSSEUpstreamHandler.received = {"path": self.path, "payload": payload}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def sse(data):
            self.wfile.write(("data: " + json.dumps(data) + "\n\n").encode("utf-8"))
            self.wfile.flush()

        # The upstream received stream=true (we want real upstream streaming).
        # Reasoning deltas, then text deltas in two chunks.
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"role": "assistant", "reasoning_content": "Think"}, "finish_reason": None}]})
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"reasoning_content": " first", "reasoning_signature": "sig-openai"}, "finish_reason": None}]})
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": "Hello"}, "finish_reason": None}]})
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"content": " world"}, "finish_reason": None}]})
        # A tool call: first chunk has id+name, second has arguments delta.
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": ""}}]}, "finish_reason": None}]})
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": "{\"q\":"}}]}, "finish_reason": None}]})
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": "\"sf\"}"}}]}, "finish_reason": None}]})
        # Final chunk with finish_reason and usage.
        sse({"id": "chatcmpl-x", "object": "chat.completion.chunk", "model": payload.get("model"),
             "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
             "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8}})
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def log_message(self, *_):
        pass


class AnthropicSSEUpstreamHandler(BaseHTTPRequestHandler):
    """An Anthropic Messages upstream that streams text and a tool_use block."""
    received = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        payload = json.loads(body.decode("utf-8"))
        AnthropicSSEUpstreamHandler.received = {"path": self.path, "payload": payload}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def sse(event, data):
            self.wfile.write(("event: " + event + "\n").encode("utf-8"))
            self.wfile.write(("data: " + json.dumps(data) + "\n\n").encode("utf-8"))
            self.wfile.flush()

        sse("message_start", {
            "type": "message_start",
            "message": {
                "id": "msg-x",
                "type": "message",
                "role": "assistant",
                "model": payload.get("model"),
                "content": [],
                "usage": {"input_tokens": 5, "output_tokens": 0},
            },
        })
        sse("content_block_start", {
            "type": "content_block_start",
            "index": 0,
            "content_block": {"type": "thinking", "thinking": ""},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "thinking_delta", "thinking": "Think"},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "thinking_delta", "thinking": " first"},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "signature_delta", "signature": "sig-anthropic"},
        })
        sse("content_block_stop", {"type": "content_block_stop", "index": 0})
        sse("content_block_start", {
            "type": "content_block_start",
            "index": 1,
            "content_block": {"type": "text", "text": ""},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 1,
            "delta": {"type": "text_delta", "text": "Hello"},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 1,
            "delta": {"type": "text_delta", "text": " world"},
        })
        sse("content_block_stop", {"type": "content_block_stop", "index": 1})
        sse("content_block_start", {
            "type": "content_block_start",
            "index": 2,
            "content_block": {"type": "tool_use", "id": "toolu_1", "name": "get_weather", "input": {}},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 2,
            "delta": {"type": "input_json_delta", "partial_json": "{\"q\":"},
        })
        sse("content_block_delta", {
            "type": "content_block_delta",
            "index": 2,
            "delta": {"type": "input_json_delta", "partial_json": "\"sf\"}"},
        })
        sse("content_block_stop", {"type": "content_block_stop", "index": 2})
        sse("message_delta", {
            "type": "message_delta",
            "delta": {"stop_reason": "tool_use", "stop_sequence": None},
            "usage": {"output_tokens": 3},
        })
        sse("message_stop", {"type": "message_stop"})

    def log_message(self, *_):
        pass


def start_server(handler, **attrs):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    for name, value in attrs.items():
        setattr(server, name, value)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


class ApiRelayTests(unittest.TestCase):
    def test_parse_curl_response_keeps_body_blank_lines(self):
        raw = (
            b"HTTP/2 200\r\ncontent-type: application/json\r\n\r\n"
            b"{\"text\":\"line1\\n\\nline2\"}"
        )
        status, headers, body = parse_curl_response(raw)
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/json")
        self.assertEqual(body, b"{\"text\":\"line1\\n\\nline2\"}")

    @unittest.skipIf(shutil.which("curl") is None, "curl is not installed")
    def test_curl_transport_streams_response_body(self):
        upstream = start_server(StreamingUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "primary",
            "providers": {
                "primary": {
                    "transport": "curl",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "upstream-key",
                }
            },
            "models": {"main-chat": {"provider": "primary", "model": "real-model"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/chat/completions",
                data=json.dumps({"model": "main-chat", "messages": [], "stream": True}).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            started = time.monotonic()
            with urlopen(request, timeout=5) as response:
                first = response.read(len(b"data: first\n\n"))
                first_elapsed = time.monotonic() - started
                rest = response.read()

            self.assertEqual(first, b"data: first\n\n")
            self.assertLess(first_elapsed, 0.8)
            self.assertEqual(rest, b"data: [DONE]\n\n")
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_admin_requires_basic_auth(self):
        config = {"api_keys": {"client-key": {"name": "test", "enabled": True}}, "providers": {}, "models": {}}
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(
                ApiRelayHandler,
                config_path=handle.name,
                upstream_timeout=5,
                admin_user="admin",
                admin_password="test-password",
            )
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"http://127.0.0.1:{relay.server_port}/admin", timeout=5)
            self.assertEqual(raised.exception.code, 401)

            token = base64.b64encode(b"admin:test-password").decode("ascii")
            request = Request(
                f"http://127.0.0.1:{relay.server_port}/admin/config",
                headers={"Authorization": f"Basic {token}"},
                method="GET",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read().decode("utf-8"))
            self.assertIn("api_keys", payload)
            html_request = Request(
                f"http://127.0.0.1:{relay.server_port}/admin",
                headers={"Authorization": f"Basic {token}"},
                method="GET",
            )
            with urlopen(html_request, timeout=5) as response:
                html = response.read().decode("utf-8")
            self.assertLess(html.index("<h2>模型别名</h2>"), html.index("<h2>API Keys</h2>"))
            self.assertIn("<h2>Token 统计</h2>", html)
            self.assertIn("modelNamePicker", html)
            self.assertIn("OpenAI Responses URL", html)
            self.assertIn("responsesBaseUrl", html)
            self.assertIn('data-model-field="think_mode"', html)
            self.assertIn("默认（不预送）", html)
            self.assertIn("开（发 on）", html)
            self.assertIn("关（发 off）", html)
            self.assertIn("data-provider-row", html)
            self.assertIn('<option value="minimax">Minimax</option>', html)
            self.assertIn('data-provider-field="preset">', html)
            self.assertIn("const adminUrl = (path) =>", html)
            self.assertIn("const adminAuthHeaders =", html)
            self.assertIn("const adminFetch = (path, options = {})", html)
            self.assertIn('<details class="row config-row model-row"', html)
            self.assertIn('<details class="row config-row provider-row"', html)
            self.assertIn("<summary>", html)
            self.assertNotIn("<th>输入</th><th>输出</th><th>总量</th><th>最后使用</th>", html)
            relay.shutdown()
            relay.server_close()

    def test_model_name_presets_initialize_once_and_respect_manual_removal(self):
        initialized = normalize_config({
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "providers": {"primary": {"base_url": "http://127.0.0.1:1/v1"}},
            "models": {"main-chat": {"provider": "primary", "model": "RealModel"}},
        })
        self.assertEqual(initialized["model_name_presets"], ["RealModel"])

        manually_empty = normalize_config({
            "model_name_presets": [],
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "providers": {"primary": {"base_url": "http://127.0.0.1:1/v1"}},
            "models": {"main-chat": {"provider": "primary", "model": "RealModel"}},
        })
        self.assertEqual(manually_empty["model_name_presets"], [])

    def test_model_think_settings_support_custom_nested_field(self):
        payload = {"model": "real-model", "messages": []}
        apply_model_request_settings(payload, {
            "think": {
                "mode": "on",
                "field": "thinking.enabled",
                "effort_field": "thinking.effort",
                "effort": "max",
            }
        })
        self.assertEqual(payload["thinking"]["enabled"], "on")
        self.assertEqual(payload["thinking"]["effort"], "max")

    def test_model_think_default_does_not_modify_payload(self):
        payload = {"model": "real-model", "messages": []}
        apply_model_request_settings(payload, {
            "think": {
                "mode": "default",
                "field": "reasoning_effort",
                "effort": "xhigh",
            }
        })
        self.assertEqual(payload, {"model": "real-model", "messages": []})

    def test_minimax_template_normalizes_thinking_type(self):
        payload = {"thinking": {"type": "enabled"}}
        normalize_minimax_thinking(payload, {"preset": "minimax"}, {"think": {"mode": "default"}})
        self.assertEqual(payload["thinking"]["type"], "adaptive")

        payload = {"thinking": {"type": "anything-else"}}
        normalize_minimax_thinking(payload, {"base_url": "https://api.minimaxi.com/v1"}, {"think": {"mode": "default"}})
        self.assertEqual(payload["thinking"]["type"], "adaptive")

        payload = {"thinking": {"type": "off"}}
        normalize_minimax_thinking(payload, {"preset": "minimax"}, {"think": {"mode": "default"}})
        self.assertEqual(payload["thinking"]["type"], "disabled")

        payload = {"thinking": {"type": "enabled"}}
        normalize_minimax_thinking(payload, {"preset": "custom", "base_url": "https://example.com/v1"}, {"think": {"mode": "default"}})
        self.assertEqual(payload["thinking"]["type"], "enabled")

        payload = {"thinking": {"type": "enabled"}, "think": "on"}
        normalize_minimax_thinking(payload, {"preset": "minimax"}, {"think": {"mode": "off"}})
        self.assertEqual(payload["thinking"]["type"], "disabled")
        self.assertNotIn("think", payload)

        payload = {"thinking": {"type": "disabled"}}
        normalize_minimax_thinking(payload, {"preset": "minimax"}, {"think": {"mode": "on"}})
        self.assertEqual(payload["thinking"]["type"], "adaptive")

        payload = {"reasoning_effort": "high"}
        normalize_minimax_thinking(payload, {"preset": "minimax"}, {"think": {"mode": "default"}})
        self.assertEqual(payload["thinking"]["type"], "adaptive")
        self.assertNotIn("reasoning_effort", payload)


    def test_model_think_off_sends_off_without_effort(self):
        payload = {"model": "real-model", "messages": []}
        apply_model_request_settings(payload, {
            "think": {
                "mode": "off",
                "field": "thinking",
                "effort_field": "reasoning_effort",
                "effort": "xhigh",
            }
        })
        self.assertEqual(payload, {"model": "real-model", "messages": [], "thinking": "off"})

    def test_target_url_accepts_v1_and_root_base_urls(self):
        self.assertEqual(
            target_url_for("https://api.example.com/v1", "/v1/chat/completions"),
            "https://api.example.com/v1/chat/completions",
        )
        self.assertEqual(
            target_url_for("https://api.example.com", "/v1/chat/completions"),
            "https://api.example.com/v1/chat/completions",
        )
        self.assertEqual(
            target_url_for("https://api.example.com/custom/v1", "/v1/models?x=1"),
            "https://api.example.com/custom/v1/models?x=1",
        )

    def test_rewrites_model_and_authorization(self):
        upstream = start_server(UpstreamHandler)
        config = {
            "client_api_keys": ["client-key"],
            "default_provider": "primary",
            "providers": {
                "primary": {
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "upstream-key",
                    "headers": {
                        "HTTP-Referer": "https://relay.example",
                        "X-Title": "API Relay",
                    },
                }
            },
            "models": {
                "main-chat": {
                    "provider": "primary",
                    "model": "real-model",
                    "think": {
                        "mode": "on",
                        "field": "thinking",
                        "effort_field": "reasoning_effort",
                        "effort": "xhigh",
                    },
                }
            },
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/chat/completions",
                data=json.dumps({"model": "main-chat", "messages": []}).encode("utf-8"),
                headers={
                    "Authorization": "Bearer client-key",
                    "Content-Type": "application/json",
                    "Origin": "https://device.example",
                    "Referer": "https://device.example/app",
                    "X-Provider-Special": "client-leak",
                },
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                response.read()

            self.assertEqual(UpstreamHandler.received["path"], "/v1/chat/completions")
            self.assertEqual(UpstreamHandler.received["authorization"], "Bearer upstream-key")
            self.assertNotIn("origin", UpstreamHandler.received["headers"])
            self.assertNotIn("referer", UpstreamHandler.received["headers"])
            self.assertNotIn("x-provider-special", UpstreamHandler.received["headers"])
            self.assertEqual(UpstreamHandler.received["headers"]["http-referer"], "https://relay.example")
            self.assertEqual(UpstreamHandler.received["headers"]["x-title"], "API Relay")
            self.assertEqual(UpstreamHandler.received["payload"]["model"], "real-model")
            self.assertEqual(UpstreamHandler.received["payload"]["thinking"], "on")
            self.assertEqual(UpstreamHandler.received["payload"]["reasoning_effort"], "xhigh")
            with open(handle.name, encoding="utf-8") as config_file:
                config_after = json.load(config_file)
            self.assertIn("real-model", config_after["model_name_presets"])
            self.assertIn("xhigh", config_after["think_effort_presets"])
            self.assertNotIn("usage", config_after["api_keys"]["client-key"])
            self.assertEqual(len(config_after["token_usage"]), 1)
            usage = config_after["token_usage"][0]
            self.assertEqual(usage["api_key_name"], "legacy-1")
            self.assertIn("legacy-1", usage["api_key_label"])
            self.assertIn("...", usage["api_key_label"])
            self.assertEqual(usage["model_alias"], "main-chat")
            self.assertEqual(usage["upstream_model"], "real-model")
            self.assertEqual(usage["provider"], "primary")
            self.assertEqual(usage["provider_type"], "openai")
            self.assertEqual(usage["status"], 200)
            self.assertEqual(usage["input_tokens"], 13)
            self.assertEqual(usage["output_tokens"], 5)
            self.assertEqual(usage["cache_creation_input_tokens"], 0)
            self.assertEqual(usage["cache_read_input_tokens"], 3)
            self.assertEqual(usage["cache_tokens"], 3)
            self.assertEqual(usage["total_tokens"], 18)
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_anthropic_route_uses_x_api_key(self):
        upstream = start_server(UpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "anthropic-main",
            "providers": {
                "anthropic-main": {
                    "type": "anthropic",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "anthropic-upstream-key",
                }
            },
            "models": {
                "claude-main": {
                    "enabled": True,
                    "provider": "anthropic-main",
                    "model": "claude-real",
                }
            },
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/messages",
                data=json.dumps({"model": "claude-main", "messages": [], "max_tokens": 10}).encode("utf-8"),
                headers={"x-api-key": "client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                response.read()

            self.assertEqual(UpstreamHandler.received["path"], "/v1/messages")
            self.assertEqual(UpstreamHandler.received["x_api_key"], "anthropic-upstream-key")
            self.assertEqual(UpstreamHandler.received["anthropic_version"], "2023-06-01")
            self.assertEqual(UpstreamHandler.received["payload"]["model"], "claude-real")
            with open(handle.name, encoding="utf-8") as config_file:
                config_after = json.load(config_file)
            self.assertNotIn("usage", config_after["api_keys"]["client-key"])
            self.assertEqual(len(config_after["token_usage"]), 1)
            usage = config_after["token_usage"][0]
            self.assertEqual(usage["api_key_name"], "test")
            self.assertIn("test", usage["api_key_label"])
            self.assertIn("...", usage["api_key_label"])
            self.assertEqual(usage["model_alias"], "claude-main")
            self.assertEqual(usage["upstream_model"], "claude-real")
            self.assertEqual(usage["provider"], "anthropic-main")
            self.assertEqual(usage["provider_type"], "anthropic")
            self.assertEqual(usage["protocol"], "anthropic")
            self.assertEqual(usage["input_tokens"], 11)
            self.assertEqual(usage["output_tokens"], 7)
            self.assertEqual(usage["cache_creation_input_tokens"], 2)
            self.assertEqual(usage["cache_read_input_tokens"], 4)
            self.assertEqual(usage["cache_tokens"], 6)
            self.assertEqual(usage["total_tokens"], 24)
            self.assertNotIn("protocol", config_after["models"]["claude-main"])
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_openai_chat_request_converts_to_anthropic_upstream_without_streaming(self):
        upstream = start_server(ConversionUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "anthropic-main",
            "providers": {
                "anthropic-main": {
                    "type": "anthropic",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "anthropic-upstream-key",
                }
            },
            "models": {"claude-openai": {"provider": "anthropic-main", "model": "claude-real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/chat/completions",
                data=json.dumps({
                    "model": "claude-openai",
                    "messages": [
                        {"role": "system", "content": "be brief"},
                        {"role": "user", "content": "hello"},
                    ],
                    "max_tokens": 99,
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read().decode("utf-8"))

            self.assertEqual(ConversionUpstreamHandler.received["path"], "/v1/messages")
            self.assertEqual(ConversionUpstreamHandler.received["x_api_key"], "anthropic-upstream-key")
            upstream_payload = ConversionUpstreamHandler.received["payload"]
            self.assertEqual(upstream_payload["model"], "claude-real")
            self.assertEqual(upstream_payload["system"], "be brief")
            self.assertEqual(upstream_payload["messages"], [{"role": "user", "content": "hello"}])
            self.assertEqual(upstream_payload["max_tokens"], 99)
            self.assertIs(upstream_payload["stream"], False)
            self.assertEqual(payload["object"], "chat.completion")
            self.assertEqual(payload["choices"][0]["message"]["content"], "anthropic text")
            self.assertEqual(payload["usage"], {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18})

            with open(handle.name, encoding="utf-8") as config_file:
                config_after = json.load(config_file)
            usage = config_after["token_usage"][0]
            self.assertEqual(usage["protocol"], "anthropic")
            self.assertEqual(usage["incoming_format"], "openai")
            self.assertEqual(usage["upstream_format"], "anthropic")
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_responses_request_converts_to_openai_chat_upstream_without_streaming(self):
        upstream = start_server(ConversionUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "openai-main",
            "providers": {
                "openai-main": {
                    "type": "openai",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "openai-upstream-key",
                }
            },
            "models": {"chat-responses": {"provider": "openai-main", "model": "openai-real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/responses",
                data=json.dumps({
                    "model": "chat-responses",
                    "instructions": "be brief",
                    "input": "hello",
                    "max_output_tokens": 25,
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read().decode("utf-8"))

            self.assertEqual(ConversionUpstreamHandler.received["path"], "/v1/chat/completions")
            self.assertEqual(ConversionUpstreamHandler.received["authorization"], "Bearer openai-upstream-key")
            upstream_payload = ConversionUpstreamHandler.received["payload"]
            self.assertEqual(upstream_payload["model"], "openai-real")
            self.assertEqual(upstream_payload["messages"], [
                {"role": "system", "content": "be brief"},
                {"role": "user", "content": "hello"},
            ])
            self.assertEqual(upstream_payload["max_tokens"], 25)
            self.assertIs(upstream_payload["stream"], False)
            self.assertEqual(payload["object"], "response")
            self.assertEqual(payload["output_text"], "openai text")
            self.assertEqual(payload["usage"], {"input_tokens": 13, "output_tokens": 5, "total_tokens": 18})
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_responses_request_translates_input_text_parts_to_openai_text_parts(self):
        upstream = start_server(ConversionUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "openai-main",
            "providers": {
                "openai-main": {
                    "type": "openai",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "openai-upstream-key",
                }
            },
            "models": {"chat-responses": {"provider": "openai-main", "model": "openai-real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            # Codex-style Responses API request: input items carry content as a list
            # of parts using Responses-API part types (input_text / input_image).
            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/responses",
                data=json.dumps({
                    "model": "chat-responses",
                    "input": [{
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": "hello"},
                            {"type": "input_image", "image_url": "https://example.com/x.png", "detail": "high"},
                        ],
                    }],
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                json.loads(response.read().decode("utf-8"))

            self.assertEqual(ConversionUpstreamHandler.received["path"], "/v1/chat/completions")
            upstream_messages = ConversionUpstreamHandler.received["payload"]["messages"]
            self.assertEqual(upstream_messages[0]["role"], "user")
            # Chat Completions expects text/image_url part types, not input_text/input_image.
            self.assertEqual(upstream_messages[0]["content"], [
                {"type": "text", "text": "hello"},
                {"type": "image_url", "image_url": {"url": "https://example.com/x.png", "detail": "high"}},
            ])
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_openai_chat_request_translates_text_parts_to_responses_input_text_parts(self):
        upstream = start_server(ConversionUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "responses-main",
            "providers": {
                "responses-main": {
                    "type": "responses",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "responses-upstream-key",
                }
            },
            "models": {"chat-openai": {"provider": "responses-main", "model": "openai-real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/chat/completions",
                data=json.dumps({
                    "model": "chat-openai",
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "hello"},
                            {"type": "image_url", "image_url": {"url": "https://example.com/x.png", "detail": "high"}},
                        ],
                    }],
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                json.loads(response.read().decode("utf-8"))

            self.assertEqual(ConversionUpstreamHandler.received["path"], "/v1/responses")
            upstream_input = ConversionUpstreamHandler.received["payload"]["input"]
            self.assertEqual(upstream_input[0]["role"], "user")
            # Responses API expects input_text/input_image part types, not text/image_url.
            self.assertEqual(upstream_input[0]["content"], [
                {"type": "input_text", "text": "hello"},
                {"type": "input_image", "image_url": "https://example.com/x.png", "detail": "high"},
            ])
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_convert_request_payload_translates_content_part_types(self):
        # responses -> openai: input_text/input_image become text/image_url
        responses_request = {
            "model": "m",
            "input": [{
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "hi"},
                    {"type": "input_image", "image_url": "https://example.com/x.png"},
                ],
            }],
        }
        openai_out = convert_request_payload(responses_request, "responses", "openai")
        self.assertEqual(openai_out["messages"][0]["content"], [
            {"type": "text", "text": "hi"},
            {"type": "image_url", "image_url": {"url": "https://example.com/x.png"}},
        ])

        # openai -> responses: text/image_url become input_text/input_image
        openai_request = {
            "model": "m",
            "messages": [{
                "role": "user",
                "content": [{"type": "text", "text": "hi"}],
            }],
        }
        responses_out = convert_request_payload(openai_request, "openai", "responses")
        self.assertEqual(responses_out["input"][0]["content"], [{"type": "input_text", "text": "hi"}])

    def test_convert_request_payload_translates_output_text_replay_parts(self):
        # When codex replays a prior assistant turn, the content arrives as
        # output_text parts (the Responses API assistant part type). These must
        # become text (Chat) / input_text (Responses) so upstream providers
        # don't reject them with "invalid part type: output_text".
        responses_request = {
            "model": "m",
            "input": [
                {"type": "message", "role": "user", "content": "hello"},
                {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "hi there", "annotations": []}]},
                {"type": "message", "role": "user", "content": "bye"},
            ],
        }
        openai_out = convert_request_payload(responses_request, "responses", "openai")
        assistant_content = openai_out["messages"][1]["content"]
        self.assertEqual(assistant_content, [{"type": "text", "text": "hi there"}])

        # Also verify output_text -> input_text for the responses target.
        responses_out = convert_request_payload(responses_request, "responses", "openai")
        # Same conversion applies when target is openai; check the part type is not output_text
        for message in openai_out["messages"]:
            content = message.get("content")
            if isinstance(content, list):
                for part in content:
                    self.assertNotEqual(part.get("type"), "output_text")

    # --- Tool-call request conversion tests (all 6 directions) ---
    #
    # The canonical tool-call transcript used across directions:
    #   user asks -> assistant calls get_weather -> tool returns -> assistant answers
    # Each source format expresses the same transcript in its own shape; after
    # conversion the target format must carry the tool calls and results, not
    # collapse them into empty/stray messages.

    OPENAI_TOOL_REQUEST = {
        "model": "m",
        "messages": [
            {"role": "user", "content": "whats the weather in sf"},
            {"role": "assistant", "content": None, "tool_calls": [
                {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
            ]},
            {"role": "tool", "tool_call_id": "call_1", "content": "{\"temp\":60}"},
            {"role": "assistant", "content": "It is 60 degrees"},
        ],
        "tools": [{"type": "function", "function": {"name": "get_weather", "description": "get weather", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}}],
        "tool_choice": "auto",
        "max_tokens": 100,
    }

    ANTHROPIC_TOOL_REQUEST = {
        "model": "m",
        "messages": [
            {"role": "user", "content": "whats the weather in sf"},
            {"role": "assistant", "content": [
                {"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}
            ]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "call_1", "content": "{\"temp\":60}"}
            ]},
            {"role": "assistant", "content": "It is 60 degrees"},
        ],
        "tools": [{"name": "get_weather", "description": "get weather", "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}}}],
        "tool_choice": {"type": "auto"},
        "max_tokens": 100,
    }

    RESPONSES_TOOL_REQUEST = {
        "model": "m",
        "input": [
            {"type": "message", "role": "user", "content": "whats the weather in sf"},
            {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}"},
            {"type": "function_call_output", "call_id": "call_1", "output": "{\"temp\":60}"},
            {"type": "message", "role": "assistant", "content": "It is 60 degrees"},
        ],
        "tools": [{"type": "function", "name": "get_weather", "description": "get weather", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}],
        "tool_choice": "auto",
    }

    def test_openai_to_anthropic_preserves_tool_calls(self):
        out = convert_request_payload(self.OPENAI_TOOL_REQUEST, "openai", "anthropic")
        messages = out["messages"]
        # assistant tool_calls -> tool_use content block
        assistant_call = messages[1]
        self.assertEqual(assistant_call["role"], "assistant")
        self.assertEqual(assistant_call["content"], [
            {"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}
        ])
        # tool result -> user message with tool_result block
        tool_result = messages[2]
        self.assertEqual(tool_result["role"], "user")
        self.assertEqual(tool_result["content"], [
            {"type": "tool_result", "tool_use_id": "call_1", "content": "{\"temp\":60}"}
        ])
        self.assertEqual(out["tools"], [{"name": "get_weather", "description": "get weather", "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}}}])
        self.assertEqual(out["tool_choice"], {"type": "auto"})

    def test_openai_to_responses_preserves_tool_calls(self):
        out = convert_request_payload(self.OPENAI_TOOL_REQUEST, "openai", "responses")
        items = out["input"]
        # user message -> input message
        self.assertEqual(items[0], {"role": "user", "content": "whats the weather in sf"})
        # assistant tool_calls -> function_call item
        self.assertEqual(items[1], {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}"})
        # tool result -> function_call_output item
        self.assertEqual(items[2], {"type": "function_call_output", "call_id": "call_1", "output": "{\"temp\":60}"})
        self.assertEqual(out["tools"], [{"type": "function", "name": "get_weather", "description": "get weather", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}])
        self.assertEqual(out["tool_choice"], "auto")

    def test_anthropic_to_openai_preserves_tool_calls(self):
        out = convert_request_payload(self.ANTHROPIC_TOOL_REQUEST, "anthropic", "openai")
        messages = out["messages"]
        # assistant tool_use -> tool_calls on assistant message
        assistant_call = messages[1]
        self.assertEqual(assistant_call["role"], "assistant")
        self.assertEqual(assistant_call["tool_calls"], [
            {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
        ])
        # tool_result -> tool role message with tool_call_id
        tool_msg = messages[2]
        self.assertEqual(tool_msg["role"], "tool")
        self.assertEqual(tool_msg["tool_call_id"], "call_1")
        self.assertEqual(tool_msg["content"], "{\"temp\":60}")
        self.assertEqual(out["tools"], [{"type": "function", "function": {"name": "get_weather", "description": "get weather", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}}])
        self.assertEqual(out["tool_choice"], "auto")

    def test_anthropic_to_responses_preserves_tool_calls(self):
        out = convert_request_payload(self.ANTHROPIC_TOOL_REQUEST, "anthropic", "responses")
        items = out["input"]
        self.assertEqual(items[0], {"role": "user", "content": "whats the weather in sf"})
        self.assertEqual(items[1], {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}"})
        self.assertEqual(items[2], {"type": "function_call_output", "call_id": "call_1", "output": "{\"temp\":60}"})
        self.assertEqual(out["tools"], [{"type": "function", "name": "get_weather", "description": "get weather", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}])

    def test_responses_to_openai_preserves_tool_calls(self):
        out = convert_request_payload(self.RESPONSES_TOOL_REQUEST, "responses", "openai")
        messages = out["messages"]
        # function_call item -> assistant tool_calls
        assistant_call = messages[1]
        self.assertEqual(assistant_call["role"], "assistant")
        # content must be null (not ""), or DeepSeek/Kimi reject with 400.
        self.assertIsNone(assistant_call["content"])
        self.assertEqual(assistant_call["tool_calls"], [
            {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
        ])
        # function_call_output -> tool role message
        tool_msg = messages[2]
        self.assertEqual(tool_msg["role"], "tool")
        self.assertEqual(tool_msg["tool_call_id"], "call_1")
        self.assertEqual(tool_msg["content"], "{\"temp\":60}")
        self.assertEqual(out["tools"], [{"type": "function", "function": {"name": "get_weather", "description": "get weather", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}}])

    def test_responses_to_anthropic_preserves_tool_calls(self):
        out = convert_request_payload(self.RESPONSES_TOOL_REQUEST, "responses", "anthropic")
        messages = out["messages"]
        assistant_call = messages[1]
        self.assertEqual(assistant_call["role"], "assistant")
        self.assertEqual(assistant_call["content"], [
            {"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}
        ])
        tool_result = messages[2]
        self.assertEqual(tool_result["role"], "user")
        self.assertEqual(tool_result["content"], [
            {"type": "tool_result", "tool_use_id": "call_1", "content": "{\"temp\":60}"}
        ])
        self.assertEqual(out["tools"], [{"name": "get_weather", "description": "get weather", "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}}}])

    def test_responses_to_openai_second_round_replay_no_empty_content(self):
        # Regression: codex replays function_call + function_call_output history
        # in a second-round request. The assistant message carrying tool_calls
        # must have content=null (not ""), or DeepSeek/Kimi reject with 400.
        second_round_request = {
            "model": "m",
            "input": [
                {"type": "message", "role": "user", "content": "whats the weather"},
                {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}"},
                {"type": "function_call_output", "call_id": "call_1", "output": "{\"temp\":60}"},
                {"type": "message", "role": "user", "content": "now for tokyo"},
            ],
            "tools": [{"type": "function", "name": "get_weather", "parameters": {"type": "object"}}],
        }
        out = convert_request_payload(second_round_request, "responses", "openai")
        messages = out["messages"]
        # The assistant message from the function_call must have content=null.
        assistant_msg = [m for m in messages if m["role"] == "assistant" and m.get("tool_calls")]
        self.assertEqual(len(assistant_msg), 1)
        self.assertIsNone(assistant_msg[0]["content"])
        # No message should have content == "" (empty string causes 400 on strict providers).
        for msg in messages:
            if msg["content"] is not None:
                self.assertNotEqual(msg["content"], "", "message has empty-string content: %s" % msg["role"])

    # --- Tool-call response conversion tests (all 6 directions) ---
    #
    # An upstream response that returns a tool call must survive conversion so
    # the agentic loop on the client can execute the tool and continue.

    OPENAI_TOOL_RESPONSE = {
        "id": "chatcmpl-x",
        "object": "chat.completion",
        "model": "m",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": None, "tool_calls": [
            {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
        ]}, "finish_reason": "tool_calls"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7},
    }

    ANTHROPIC_TOOL_RESPONSE = {
        "id": "msg-x",
        "type": "message",
        "role": "assistant",
        "model": "m",
        "content": [{"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}],
        "stop_reason": "tool_use",
        "usage": {"input_tokens": 5, "output_tokens": 2},
    }

    RESPONSES_TOOL_RESPONSE = {
        "id": "resp-x",
        "object": "response",
        "status": "completed",
        "model": "m",
        "output": [
            {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}", "status": "completed"}
        ],
        "usage": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7},
    }

    def test_openai_response_to_anthropic_preserves_tool_calls(self):
        out = convert_response_payload(self.OPENAI_TOOL_RESPONSE, "openai", "anthropic")
        self.assertEqual(out["stop_reason"], "tool_use")
        self.assertEqual(out["content"], [{"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}])

    def test_openai_response_to_responses_preserves_tool_calls(self):
        out = convert_response_payload(self.OPENAI_TOOL_RESPONSE, "openai", "responses")
        function_calls = [item for item in out["output"] if item.get("type") == "function_call"]
        self.assertEqual(len(function_calls), 1)
        self.assertEqual(function_calls[0]["call_id"], "call_1")
        self.assertEqual(function_calls[0]["name"], "get_weather")
        self.assertEqual(function_calls[0]["arguments"], "{\"q\":\"sf\"}")

    def test_anthropic_response_to_openai_preserves_tool_calls(self):
        out = convert_response_payload(self.ANTHROPIC_TOOL_RESPONSE, "anthropic", "openai")
        message = out["choices"][0]["message"]
        self.assertEqual(message["tool_calls"], [
            {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
        ])
        self.assertEqual(out["choices"][0]["finish_reason"], "tool_calls")

    def test_anthropic_response_to_responses_preserves_tool_calls(self):
        out = convert_response_payload(self.ANTHROPIC_TOOL_RESPONSE, "anthropic", "responses")
        function_calls = [item for item in out["output"] if item.get("type") == "function_call"]
        self.assertEqual(len(function_calls), 1)
        self.assertEqual(function_calls[0]["call_id"], "call_1")
        self.assertEqual(function_calls[0]["name"], "get_weather")
        self.assertEqual(function_calls[0]["arguments"], "{\"q\":\"sf\"}")

    def test_responses_response_to_openai_preserves_tool_calls(self):
        out = convert_response_payload(self.RESPONSES_TOOL_RESPONSE, "responses", "openai")
        message = out["choices"][0]["message"]
        self.assertEqual(message["tool_calls"], [
            {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
        ])
        self.assertEqual(out["choices"][0]["finish_reason"], "tool_calls")

    def test_responses_response_to_anthropic_preserves_tool_calls(self):
        out = convert_response_payload(self.RESPONSES_TOOL_RESPONSE, "responses", "anthropic")
        self.assertEqual(out["stop_reason"], "tool_use")
        self.assertEqual(out["content"], [{"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}])

    # --- End-to-end tool-call tests (the real codex scenario) ---

    def test_codex_responses_request_with_tool_calls_works_through_openai_upstream(self):
        upstream = start_server(ToolCallUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "openai-main",
            "providers": {
                "openai-main": {
                    "type": "openai",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "openai-upstream-key",
                }
            },
            "models": {"m": {"provider": "openai-main", "model": "real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            # Codex-style Responses API request: input_text content parts AND
            # function_call / function_call_output items in the same transcript.
            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/responses",
                data=json.dumps({
                    "model": "m",
                    "input": [
                        {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "weather in sf"}]},
                        {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": "{\"q\":\"sf\"}"},
                        {"type": "function_call_output", "call_id": "call_1", "output": "{\"temp\":60}"},
                        {"type": "message", "role": "assistant", "content": "It is 60"},
                    ],
                    "tools": [{"type": "function", "name": "get_weather", "parameters": {"type": "object"}}],
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read().decode("utf-8"))

            # Upstream received a valid Chat Completions request.
            self.assertEqual(ToolCallUpstreamHandler.received["path"], "/v1/chat/completions")
            upstream_payload = ToolCallUpstreamHandler.received["payload"]
            upstream_messages = upstream_payload["messages"]
            # input_text -> text part type (not input_text)
            self.assertEqual(upstream_messages[0]["content"], [{"type": "text", "text": "weather in sf"}])
            # function_call -> assistant tool_calls with content=null (not "")
            self.assertEqual(upstream_messages[1]["role"], "assistant")
            self.assertIsNone(upstream_messages[1]["content"])
            self.assertEqual(upstream_messages[1]["tool_calls"], [
                {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
            ])
            # function_call_output -> tool role message with tool_call_id
            self.assertEqual(upstream_messages[2]["role"], "tool")
            self.assertEqual(upstream_messages[2]["tool_call_id"], "call_1")
            self.assertEqual(upstream_messages[2]["content"], "{\"temp\":60}")
            # tools converted to OpenAI shape
            self.assertEqual(upstream_payload["tools"], [{"type": "function", "function": {"name": "get_weather", "parameters": {"type": "object"}}}])

            # Response converted back to Responses shape with a function_call output item.
            self.assertEqual(payload["object"], "response")
            function_calls = [item for item in payload["output"] if item.get("type") == "function_call"]
            self.assertEqual(len(function_calls), 1)
            self.assertEqual(function_calls[0]["call_id"], "call_1")
            self.assertEqual(function_calls[0]["name"], "get_weather")
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_openai_chat_request_with_tool_calls_works_through_anthropic_upstream(self):
        upstream = start_server(ToolCallUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "anthropic-main",
            "providers": {
                "anthropic-main": {
                    "type": "anthropic",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "anthropic-upstream-key",
                }
            },
            "models": {"m": {"provider": "anthropic-main", "model": "real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/chat/completions",
                data=json.dumps({
                    "model": "m",
                    "messages": [
                        {"role": "user", "content": "weather in sf"},
                        {"role": "assistant", "content": None, "tool_calls": [
                            {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
                        ]},
                        {"role": "tool", "tool_call_id": "call_1", "content": "{\"temp\":60}"},
                    ],
                    "tools": [{"type": "function", "function": {"name": "get_weather", "parameters": {"type": "object"}}}],
                    "tool_choice": "auto",
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read().decode("utf-8"))

            # Upstream received a valid Anthropic Messages request.
            self.assertEqual(ToolCallUpstreamHandler.received["path"], "/v1/messages")
            upstream_payload = ToolCallUpstreamHandler.received["payload"]
            upstream_messages = upstream_payload["messages"]
            # assistant tool_calls -> tool_use content block
            self.assertEqual(upstream_messages[1]["role"], "assistant")
            self.assertEqual(upstream_messages[1]["content"], [
                {"type": "tool_use", "id": "call_1", "name": "get_weather", "input": {"q": "sf"}}
            ])
            # tool message -> user message with tool_result block
            self.assertEqual(upstream_messages[2]["role"], "user")
            self.assertEqual(upstream_messages[2]["content"], [
                {"type": "tool_result", "tool_use_id": "call_1", "content": "{\"temp\":60}"}
            ])
            # tools converted to Anthropic shape (input_schema, not parameters)
            self.assertEqual(upstream_payload["tools"], [{"name": "get_weather", "input_schema": {"type": "object"}}])

            # Response converted back to Chat Completions shape with tool_calls.
            self.assertEqual(payload["object"], "chat.completion")
            message = payload["choices"][0]["message"]
            self.assertEqual(message["tool_calls"], [
                {"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{\"q\":\"sf\"}"}}
            ])
            self.assertEqual(payload["choices"][0]["finish_reason"], "tool_calls")
            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    # --- Streaming: Chat Completions SSE -> Responses API SSE ---

    def _parse_sse_stream(self, raw):
        """Parse a raw SSE byte stream into a list of (event, data) dicts."""
        events = []
        text = raw.decode("utf-8", errors="replace")
        for block in text.split("\n\n"):
            event_type = None
            data_lines = []
            for line in block.split("\n"):
                if line.startswith("event: "):
                    event_type = line[7:].strip()
                elif line.startswith("data: "):
                    data_lines.append(line[6:])
            if data_lines:
                data_str = "\n".join(data_lines).strip()
                if data_str == "[DONE]":
                    events.append({"event": event_type, "data": "[DONE]"})
                else:
                    try:
                        events.append({"event": event_type, "data": json.loads(data_str)})
                    except json.JSONDecodeError:
                        events.append({"event": event_type, "data": data_str})
        return events

    def test_streaming_responses_request_converts_chat_sse_to_responses_sse(self):
        upstream = start_server(ChatSSEUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "openai-main",
            "providers": {
                "openai-main": {
                    "type": "openai",
                    "transport": "curl",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "openai-upstream-key",
                }
            },
            "models": {"m": {"provider": "openai-main", "model": "real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=10)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/responses",
                data=json.dumps({
                    "model": "m",
                    "input": "hello",
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("text/event-stream", response.headers.get("Content-Type", ""))
                raw_body = response.read()

            # Upstream must have received stream=true (we forward streaming to upstream).
            self.assertEqual(ChatSSEUpstreamHandler.received["path"], "/v1/chat/completions")
            self.assertIs(ChatSSEUpstreamHandler.received["payload"]["stream"], True)

            events = self._parse_sse_stream(raw_body)
            event_types = [e["event"] for e in events]
            # The full lifecycle must be present so codex's SDK can complete.
            self.assertIn("response.created", event_types)
            self.assertIn("response.output_text.delta", event_types)
            self.assertIn("response.completed", event_types)

            # Text deltas carry the streamed content.
            text_deltas = [e["data"]["delta"] for e in events
                           if e["event"] == "response.output_text.delta"]
            self.assertEqual("".join(text_deltas), "Hello world")

            # Tool call was split across chunks; the completed function_call must be assembled.
            output_item_dones = [e["data"]["item"] for e in events
                                 if e["event"] == "response.output_item.done"
                                 and e["data"].get("item", {}).get("type") == "function_call"]
            self.assertEqual(len(output_item_dones), 1)
            self.assertEqual(output_item_dones[0]["name"], "get_weather")
            self.assertEqual(output_item_dones[0]["arguments"], "{\"q\":\"sf\"}")

            # The final response.completed event carries usage.
            completed = [e["data"] for e in events if e["event"] == "response.completed"]
            self.assertEqual(len(completed), 1)
            self.assertEqual(completed[0]["response"]["usage"]["input_tokens"], 5)
            self.assertEqual(completed[0]["response"]["usage"]["output_tokens"], 3)

            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    @unittest.skipIf(shutil.which("curl") is None, "curl is not installed")
    def test_streaming_anthropic_request_converts_chat_sse_to_anthropic_sse(self):
        upstream = start_server(ChatSSEUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "openai-main",
            "providers": {
                "openai-main": {
                    "type": "openai",
                    "transport": "curl",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "openai-upstream-key",
                }
            },
            "models": {"m": {"provider": "openai-main", "model": "real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=10)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/messages",
                data=json.dumps({
                    "model": "m",
                    "messages": [{"role": "user", "content": "hello"}],
                    "max_tokens": 64,
                    "stream": True,
                }).encode("utf-8"),
                headers={"x-api-key": "client-key", "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("text/event-stream", response.headers.get("Content-Type", ""))
                raw_body = response.read()

            self.assertEqual(ChatSSEUpstreamHandler.received["path"], "/v1/chat/completions")
            self.assertIs(ChatSSEUpstreamHandler.received["payload"]["stream"], True)

            events = self._parse_sse_stream(raw_body)
            event_types = [event["event"] for event in events]
            self.assertIn("message_start", event_types)
            self.assertIn("content_block_delta", event_types)
            self.assertIn("message_delta", event_types)
            self.assertIn("message_stop", event_types)

            thinking_deltas = [
                event["data"]["delta"]["thinking"]
                for event in events
                if event["event"] == "content_block_delta"
                and event["data"].get("delta", {}).get("type") == "thinking_delta"
            ]
            self.assertEqual("".join(thinking_deltas), "Think first")
            signatures = [
                event["data"]["delta"]["signature"]
                for event in events
                if event["event"] == "content_block_delta"
                and event["data"].get("delta", {}).get("type") == "signature_delta"
            ]
            self.assertEqual(signatures, ["sig-openai"])

            text_deltas = [
                event["data"]["delta"]["text"]
                for event in events
                if event["event"] == "content_block_delta"
                and event["data"].get("delta", {}).get("type") == "text_delta"
            ]
            self.assertEqual("".join(text_deltas), "Hello world")

            tool_starts = [
                event["data"]["content_block"]
                for event in events
                if event["event"] == "content_block_start"
                and event["data"].get("content_block", {}).get("type") == "tool_use"
            ]
            self.assertEqual(tool_starts[0]["id"], "call_1")
            self.assertEqual(tool_starts[0]["name"], "get_weather")
            argument_deltas = [
                event["data"]["delta"]["partial_json"]
                for event in events
                if event["event"] == "content_block_delta"
                and event["data"].get("delta", {}).get("type") == "input_json_delta"
            ]
            self.assertEqual("".join(argument_deltas), "{\"q\":\"sf\"}")

            final_deltas = [event["data"] for event in events if event["event"] == "message_delta"]
            self.assertEqual(final_deltas[-1]["delta"]["stop_reason"], "tool_use")
            self.assertEqual(final_deltas[-1]["usage"]["output_tokens"], 3)

            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    @unittest.skipIf(shutil.which("curl") is None, "curl is not installed")
    def test_streaming_openai_chat_request_converts_anthropic_sse_to_chat_sse(self):
        upstream = start_server(AnthropicSSEUpstreamHandler)
        config = {
            "api_keys": {"client-key": {"name": "test", "enabled": True}},
            "default_provider": "anthropic-main",
            "providers": {
                "anthropic-main": {
                    "type": "anthropic",
                    "transport": "curl",
                    "base_url": f"http://127.0.0.1:{upstream.server_port}/v1",
                    "api_key": "anthropic-upstream-key",
                }
            },
            "models": {"m": {"provider": "anthropic-main", "model": "claude-real"}},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=10)

            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/chat/completions",
                data=json.dumps({
                    "model": "m",
                    "messages": [{"role": "user", "content": "hello"}],
                    "stream": True,
                }).encode("utf-8"),
                headers={"Authorization": "Bearer client-key", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("text/event-stream", response.headers.get("Content-Type", ""))
                raw_body = response.read()

            self.assertEqual(AnthropicSSEUpstreamHandler.received["path"], "/v1/messages")
            self.assertIs(AnthropicSSEUpstreamHandler.received["payload"]["stream"], True)

            events = self._parse_sse_stream(raw_body)
            chunks = [e["data"] for e in events if isinstance(e["data"], dict)]
            reasoning_deltas = [
                chunk["choices"][0]["delta"]["reasoning_content"]
                for chunk in chunks
                if chunk["choices"][0]["delta"].get("reasoning_content")
            ]
            self.assertEqual("".join(reasoning_deltas), "Think first")
            signatures = [
                chunk["choices"][0]["delta"]["reasoning_signature"]
                for chunk in chunks
                if chunk["choices"][0]["delta"].get("reasoning_signature")
            ]
            self.assertEqual(signatures, ["sig-anthropic"])

            text_deltas = [
                chunk["choices"][0]["delta"]["content"]
                for chunk in chunks
                if chunk["choices"][0]["delta"].get("content")
            ]
            self.assertEqual("".join(text_deltas), "Hello world")

            tool_deltas = [
                chunk["choices"][0]["delta"]["tool_calls"][0]
                for chunk in chunks
                if chunk["choices"][0]["delta"].get("tool_calls")
            ]
            self.assertEqual(tool_deltas[0]["id"], "toolu_1")
            self.assertEqual(tool_deltas[0]["function"]["name"], "get_weather")
            argument_deltas = [delta["function"]["arguments"] for delta in tool_deltas if delta.get("function", {}).get("arguments")]
            self.assertEqual("".join(argument_deltas), "{\"q\":\"sf\"}")

            final_chunks = [chunk for chunk in chunks if chunk["choices"][0].get("finish_reason")]
            self.assertEqual(final_chunks[-1]["choices"][0]["finish_reason"], "tool_calls")
            self.assertEqual(final_chunks[-1]["usage"], {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8})

            relay.shutdown()
            relay.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_rejects_bad_client_key(self):
        config = {
            "client_api_keys": ["client-key"],
            "default_provider": "primary",
            "providers": {"primary": {"base_url": "http://127.0.0.1:1/v1"}},
            "models": {},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as handle:
            json.dump(config, handle)
            handle.flush()
            relay = start_server(ApiRelayHandler, config_path=handle.name, upstream_timeout=5)
            request = Request(
                f"http://127.0.0.1:{relay.server_port}/v1/models",
                headers={"Authorization": "Bearer wrong"},
                method="GET",
            )
            with self.assertRaises(HTTPError) as raised:
                urlopen(request, timeout=5)
            self.assertEqual(raised.exception.code, 401)
            relay.shutdown()
            relay.server_close()


if __name__ == "__main__":
    unittest.main()
