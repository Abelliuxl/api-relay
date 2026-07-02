# api-relay

`api-relay` is a small Python standard-library API relay for OpenAI-compatible
and Anthropic-compatible clients. It lets you point multiple devices at one
stable relay URL and relay API key, while changing upstream providers, model
aliases, headers, and provider keys from a password-protected WebUI.

The project is intentionally dependency-light: the server runs with Python 3 and
uses `curl` only for upstreams that block Python HTTP client fingerprints.

## Features

- Password-protected admin WebUI.
- Multiple upstream providers/subscriptions.
- Provider protocol selection: OpenAI-compatible chat, Anthropic, or OpenAI
  Responses.
- Automatic non-streaming conversion when the request format differs from the
  upstream provider format.
- Model aliases with enabled/disabled state and selected upstream provider.
- Model name history picker with removable, case-sensitive suggestions.
- Model-level Think settings:
  - `default`: do not modify the request.
  - `on`: inject a switch field with `on`.
  - `off`: inject a switch field with `off`.
  - Optional provider-specific effort field/value when Think is `on`.
- Multiple relay API keys for different devices or apps.
- Per-request token usage records with filters and grouped summaries.
- Request header cleaning, with provider-specific extra headers configured in
  the WebUI.
- Streaming response forwarding when request and upstream formats match.
- Provider presets, including an `opencode-go` preset.

## Endpoints

Assuming the relay is served at `https://example.com/ai`:

```text
Admin UI:            https://example.com/ai/admin
OpenAI Chat Base URL:  https://example.com/ai/v1
Responses URL:         https://example.com/ai/v1/responses
Anthropic Base URL:    https://example.com/ai
```

For OpenAI-compatible clients, use:

```text
Authorization: Bearer <relay-api-key>
```

For Anthropic clients, use the same relay key as `x-api-key`; the relay replaces
it with the real upstream Anthropic key before forwarding.

## Quick Start

```bash
cp config.example.json config.json
API_RELAY_ADMIN_USER=admin \
API_RELAY_ADMIN_PASSWORD='replace-this-password' \
python3 api_relay.py --host 127.0.0.1 --port 8094 --config config.json
```

Open:

```text
http://127.0.0.1:8094/admin
```

Then create at least one relay API key, provider, and model alias in the WebUI.

## Configuration

Runtime configuration is stored in `config.json`. This file contains relay API
keys, upstream API keys, provider headers, and token usage records, so it must
not be committed. `.gitignore` excludes it by default.

Use `config.example.json` as a safe template.

### Providers

Each provider has:

- `type`: `openai`, `anthropic`, or `responses`.
- `transport`: `urllib` or `curl`.
- `base_url`: upstream API base URL.
- `api_key`: upstream provider key.
- `headers`: provider-specific headers to inject.

The relay does not forward arbitrary client headers. It keeps only protocol
essentials such as `Content-Type`, `Accept`, `OpenAI-Beta`,
`Anthropic-Version`, and `Anthropic-Beta`, then applies configured provider
headers.

### Model Aliases

Each model alias can set:

- `provider`: which upstream provider to use.
- `model`: the real upstream model name.
- `think.mode`: `default`, `on`, or `off`.
- `think.field`: switch field injected for `on` or `off`, for example `think`
  or `thinking.enabled`.
- `think.on_value` / `think.off_value`: defaults to `on` and `off`.
- `think.effort_field`: optional effort field used only when mode is `on`.
- `think.effort`: optional effort value such as `low`, `medium`, `high`,
  `xhigh`, `max`, or a provider-specific custom value.

`default` mode is a true no-op: the relay does not add or change any Think
field.

### Token Usage

Token usage is recorded as per-request rows in `token_usage`. Each row includes:

- API key name and masked key.
- Model alias and upstream model.
- Provider and provider type.
- Protocol and status code.
- Input, output, cache-write, cache-read, cache total, and total tokens.

Token counts come from upstream `usage` fields. If an upstream omits usage
metadata, token counts remain zero for that request.

## Deployment

The generic deployment script uses `rsync` and `supervisor`.

```bash
REMOTE_HOST=your-server \
REMOTE_DIR=/opt/api-relay \
APP_USER=ubuntu \
./scripts/deploy.sh
```

The script excludes `config.json` and env files. On the remote host it creates a
private env file if one does not exist:

```text
/opt/api-relay/api-relay.env
```

Edit that file on the server and set strong credentials:

```bash
API_RELAY_ADMIN_USER=admin
API_RELAY_ADMIN_PASSWORD=replace-this-password
```

The deploy script will not overwrite an existing `config.json`.

## Smoke Tests

```bash
curl http://127.0.0.1:8094/health
curl http://127.0.0.1:8094/v1/models \
  -H "Authorization: Bearer <relay-api-key>"
```

## Security Notes

- Do not commit `config.json`, env files, upstream API keys, relay API keys, or
  token usage records.
- Use a strong admin password.
- Put the relay behind HTTPS before using it from remote devices.
- Treat relay API keys like real provider keys. They can spend upstream quota.
