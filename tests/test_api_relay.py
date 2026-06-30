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

from api_relay import ApiRelayHandler, apply_model_request_settings, normalize_config, parse_curl_response, target_url_for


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
            self.assertIn('data-model-field="think_mode"', html)
            self.assertIn("默认（不预送）", html)
            self.assertIn("开（发 on）", html)
            self.assertIn("关（发 off）", html)
            self.assertIn("data-provider-row", html)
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
