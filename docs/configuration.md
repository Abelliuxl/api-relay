# Configuration Reference

`api-relay` reads a JSON config file on every request. The default path is
`config.json`, and a safe template is provided as `config.example.json`.

Do not commit a live `config.json`.

## Top-Level Fields

```json
{
  "api_keys": {},
  "client_api_keys": [],
  "default_provider": "openai_primary",
  "providers": {},
  "models": {},
  "model_name_presets": [],
  "think_effort_presets": [],
  "token_usage": []
}
```

## Relay API Keys

`api_keys` stores the relay keys that clients use.

```json
{
  "sk-relay_example": {
    "name": "Laptop",
    "enabled": true,
    "created_at": "2026-06-30T00:00:00Z"
  }
}
```

`client_api_keys` is kept for compatibility with older configs and is normalized
into `api_keys` automatically.

## Providers

```json
{
  "openai_primary": {
    "preset": "custom",
    "type": "openai",
    "transport": "urllib",
    "base_url": "https://api.example.com/v1",
    "api_key": "replace-with-upstream-key",
    "headers": {}
  }
}
```

Provider fields:

- `preset`: `custom`, `opencode-go`, or a future preset name.
- `type`: `openai`, `anthropic`, or `responses`.
- `transport`: `urllib` or `curl`.
- `base_url`: upstream base URL.
- `api_key`: upstream API key.
- `headers`: extra provider headers injected by the relay.

## Models

```json
{
  "main-chat": {
    "enabled": true,
    "provider": "openai_primary",
    "model": "real-upstream-model",
    "think": {
      "mode": "default",
      "field": "think",
      "on_value": "on",
      "off_value": "off",
      "effort_field": "reasoning_effort",
      "effort": ""
    }
  }
}
```

`think.mode` behavior:

- `default`: no-op. The relay does not add or change Think fields.
- `on`: injects `think.field` with `think.on_value`.
- `off`: injects `think.field` with `think.off_value`.

When `mode` is `on`, `effort_field` and `effort` can optionally inject a
provider-specific effort value. Fields support dotted paths such as
`thinking.effort`.

## Token Usage

`token_usage` stores per-request accounting rows. It can grow over time, so the
server keeps only the most recent records up to its configured retention limit.

Each row includes the API key label, model alias, upstream model, provider,
status, protocol, and token counts.
