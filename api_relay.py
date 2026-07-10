#!/usr/bin/env python3
import argparse
import base64
import datetime
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}

REQUEST_HEADERS_TO_SKIP = HOP_BY_HOP_HEADERS | {
    "authorization",
    "content-length",
    "host",
    "x-api-key",
}

UPSTREAM_HEADER_ALLOWLIST = {
    "accept",
    "content-type",
    "openai-beta",
    "anthropic-beta",
    "anthropic-version",
}

DEFAULT_CONFIG = {
    "client_api_keys": [],
    "api_keys": {},
    "default_provider": "",
    "providers": {},
    "models": {},
    "model_name_presets": [],
    "think_effort_presets": ["low", "medium", "high", "xhigh", "max"],
    "token_usage": [],
}

MAX_TOKEN_USAGE_RECORDS = 10000

TOKEN_COUNT_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "cache_tokens",
    "total_tokens",
)


ADMIN_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>API Relay Admin</title>
  <style>
    :root {
      color-scheme: light dark;
      /* ── Material Design 3 Color System ── */
      --md-primary: #6750a4;
      --md-primary-container: #eaddff;
      --md-on-primary: #ffffff;
      --md-on-primary-container: #21005d;
      --md-secondary: #625b71;
      --md-secondary-container: #e8def8;
      --md-error: #b3261e;
      --md-error-container: #f9dedc;
      --md-outline: #79747e;
      --md-outline-variant: #cac4d0;
      /* ── Spec-requested variable names ── */
      --primary: var(--md-primary);
      --primary-container: var(--md-primary-container);
      --on-primary: var(--md-on-primary);
      --on-primary-container: var(--md-on-primary-container);
      --secondary: var(--md-secondary);
      --secondary-container: var(--md-secondary-container);
      --error: var(--md-error);
      --error-container: var(--md-error-container);
      --outline: var(--md-outline);
      --outline-variant: var(--md-outline-variant);
      --surface: #ffffff;
      --surface-variant: #f8f9fa;
      --text-secondary: #6c757d;
      /* ── Theme Variables (backwards-compatible) ── */
      --bg: #f5f5f5;
      --panel: #ffffff;
      --row: #f8f9fa;
      --row-alt: #f1f3f5;
      --text: #1a1a2e;
      --muted: #6c757d;
      --line: #cac4d0;
      --strong-line: #79747e;
      --accent: #6750a4;
      --danger: #b3261e;
      --ok: #16803c;
      /* ── Semantic Utilities ── */
      --success: #16803c;
      --success-container: #d4edda;
      --shadow: 0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24);
      --shadow-md: 0 3px 6px rgba(0,0,0,0.15), 0 2px 4px rgba(0,0,0,0.12);
      --shadow-lg: 0 10px 20px rgba(0,0,0,0.15), 0 3px 6px rgba(0,0,0,0.10);
      --radius: 12px;
      --radius-sm: 8px;
      --radius-xs: 4px;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        /* ── Material Design 3 Dark ── */
        --md-primary: #d0bcff;
        --md-primary-container: #4f378b;
        --md-on-primary: #381e72;
        --md-on-primary-container: #eaddff;
        --md-secondary: #ccc2dc;
        --md-secondary-container: #4a4458;
        --md-error: #f2b8b5;
        --md-error-container: #8c1d18;
        --md-outline: #938f99;
        --md-outline-variant: #49454f;
        /* ── Spec-requested variable names ── */
        --primary: var(--md-primary);
        --primary-container: var(--md-primary-container);
        --on-primary: var(--md-on-primary);
        --on-primary-container: var(--md-on-primary-container);
        --secondary: var(--md-secondary);
        --secondary-container: var(--md-secondary-container);
        --error: var(--md-error);
        --error-container: var(--md-error-container);
        --outline: var(--md-outline);
        --outline-variant: var(--md-outline-variant);
        --surface: #1e1e1e;
        --surface-variant: #2d2d2d;
        --text-secondary: #a9a9a9;
        /* ── Theme Variables (backwards-compatible) ── */
        --bg: #121212;
        --panel: #1e1e1e;
        --row: #2d2d2d;
        --row-alt: #252525;
        --text: #e6e1e5;
        --muted: #a9a9a9;
        --line: #49454f;
        --strong-line: #938f99;
        --accent: #d0bcff;
        --danger: #f2b8b5;
        --ok: #6fdb91;
        /* ── Semantic Utilities ── */
        --success: #6fdb91;
        --success-container: #0d3b1f;
        --shadow: 0 1px 3px rgba(0,0,0,0.3), 0 1px 2px rgba(0,0,0,0.4);
        --shadow-md: 0 3px 6px rgba(0,0,0,0.4), 0 2px 4px rgba(0,0,0,0.3);
        --shadow-lg: 0 10px 20px rgba(0,0,0,0.4), 0 3px 6px rgba(0,0,0,0.3);
      }
    }
    * { box-sizing: border-box; margin:0; padding:0; }
    body { margin:0; background:var(--bg); color:var(--text); font:14px/1.6 'Inter',-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; min-height:100vh; }
    header { position:sticky; top:0; z-index:100; display:flex; align-items:center; justify-content:space-between; gap:24px; padding:20px 32px; border-bottom:1px solid var(--outline-variant); background:var(--surface); box-shadow:var(--shadow-md); }
    h1 { margin:0; font-size:24px; font-weight:700; color:var(--primary); letter-spacing:-0.5px; }
    main { max-width:1400px; margin:0 auto; padding:40px 32px; }
    section { margin-bottom:48px; }
    .section-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:24px; gap:16px; }
    .section-title { font-size:20px; font-weight:700; color:var(--text); display:flex; align-items:center; gap:12px; }
    .section-title::before { content:''; width:4px; height:24px; background:var(--primary); border-radius:2px; }
    h2 { margin:0 0 10px; font-size:15px; color:var(--text); font-weight:600; }
    .panel { background:var(--surface); border:1px solid var(--outline-variant); border-radius:var(--radius); overflow:hidden; box-shadow:var(--shadow); transition:box-shadow 0.3s cubic-bezier(0.4,0,0.2,1); }
    .panel:hover { box-shadow:var(--shadow-md); }
    .toolbar { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
    button { min-height:32px; border:1px solid var(--line); border-radius:6px; background:var(--panel); color:var(--text); padding:5px 9px; cursor:pointer; }
    button.primary { background:var(--accent); border-color:var(--accent); color:white; }
    button.danger { color:var(--danger); }
    button.icon { min-width:32px; padding:5px 8px; font-weight:700; }
    .btn {
      display:inline-flex;
      align-items:center;
      justify-content:center;
      gap:8px;
      padding:12px 24px;
      border:none;
      border-radius:var(--radius-sm);
      font-family:inherit;
      font-size:14px;
      font-weight:600;
      cursor:pointer;
      transition:all 0.2s cubic-bezier(0.4,0,0.2,1);
      position:relative;
      overflow:hidden;
      min-height:44px;
    }
    .btn::after {
      content:'';
      position:absolute;
      inset:0;
      background:currentColor;
      opacity:0;
      transition:opacity 0.2s;
    }
    .btn:hover::after {
      opacity:0.08;
    }
    .btn:active::after {
      opacity:0.12;
    }
    .btn-primary {
      background:var(--primary);
      color:var(--on-primary);
      box-shadow:var(--shadow);
    }
    .btn-primary:hover {
      box-shadow:var(--shadow-md);
      transform:translateY(-1px);
    }
    .btn-outline {
      background:transparent;
      color:var(--primary);
      border:2px solid var(--primary);
    }
    .btn-outline:hover {
      background:var(--primary-container);
    }
    .btn-text {
      background:transparent;
      color:var(--primary);
      padding:12px 16px;
    }
    .btn-danger {
      background:var(--error);
      color:white;
    }
    .btn-danger:hover {
      background:var(--error-container);
      color:var(--error);
    }
    input, select, textarea {
      width:100%;
      min-height:48px;
      border:2px solid var(--outline-variant);
      border-radius:var(--radius-sm);
      padding:14px 16px;
      background:var(--surface);
      color:var(--text);
      font:inherit;
      transition:all 0.2s cubic-bezier(0.4,0,0.2,1);
    }
    input:focus, select:focus, textarea:focus {
      outline:none;
      border-color:var(--primary);
      box-shadow:0 0 0 3px var(--primary-container);
    }
    input:hover:not(:focus), select:hover:not(:focus), textarea:hover:not(:focus) {
      border-color:var(--outline);
    }
    input::placeholder, textarea::placeholder {
      color:var(--text-secondary);
    }
    select {
      appearance:none;
      background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%236c757d' d='M6 8L1 3h10z'/%3E%3C/svg%3E");
      background-repeat:no-repeat;
      background-position:right 16px center;
      padding-right:40px;
    }
    textarea {
      min-height:100px;
      resize:vertical;
      font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
    }
    table { width:100%; border-collapse:collapse; background:var(--surface); }
    thead { background:var(--surface-variant); }
    th, td { border-bottom:1px solid var(--outline-variant); padding:16px 20px; text-align:left; vertical-align:top; }
    th { color:var(--text-secondary); font-weight:700; font-size:12px; text-transform:uppercase; letter-spacing:0.5px; border-bottom:2px solid var(--outline-variant); }
    tr:hover td { background:var(--surface-variant); }
    tr:last-child td { border-bottom:0; }
    .grid { display:grid; grid-template-columns: repeat(12, 1fr); gap:8px; align-items:start; }
    .span-1 { grid-column: span 1; } .span-2 { grid-column: span 2; } .span-3 { grid-column: span 3; } .span-4 { grid-column: span 4; } .span-5 { grid-column: span 5; } .span-6 { grid-column: span 6; } .span-12 { grid-column: span 12; }
    .row { padding:20px 24px; border-bottom:1px solid var(--outline-variant); background:var(--surface); }
    .row:nth-child(even) { background:var(--surface-variant); }
    .row:last-child { border-bottom:0; }
    .row.toolbar { display:flex; flex-wrap:wrap; gap:12px; align-items:center; padding:20px 24px; background:var(--surface-variant); border-bottom:1px solid var(--outline-variant); }
    .config-row { border-left:4px solid var(--outline-variant); transition:all 0.2s; }
    .config-row:hover { background:var(--surface-variant); }
    .model-row { border-left-color:var(--primary); }
    .provider-row { border-left-color:var(--secondary); }
    details.config-row { padding:0; }
    details.config-row > summary { list-style:none; display:grid; grid-template-columns: 40px 2fr 1.1fr 1.3fr minmax(220px, 4fr) 1fr; gap:16px; align-items:center; padding:20px 24px; cursor:pointer; transition:background 0.2s; }
    details.config-row > summary:hover { background:var(--surface-variant); }
    details.config-row > summary::-webkit-details-marker { display:none; }
    details.config-row > summary::before { content:"›"; font-size:18px; color:var(--text-secondary); transform:rotate(0deg); transition:transform 0.3s cubic-bezier(0.4,0,0.2,1); display:flex; align-items:center; justify-content:center; width:24px; height:24px; }
    details[open].config-row > summary::before { transform:rotate(90deg); }
    .summary-main { font-weight:600; font-size:16px; }
    .summary-pill { color:var(--text-secondary); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:14px; }
    .details-body { padding:0 24px 24px; border-top:1px solid var(--outline-variant); }
    .muted { color:var(--muted); }
    .hint { color:var(--muted); font-size:12px; margin-top:3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .ok { color:var(--ok); }
    .danger-text { color:var(--danger); }
    .key { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; word-break:break-all; font-size:12px; color:var(--text-secondary); }
    .status { min-height:20px; color:var(--muted); }
    label {
      display:block;
      margin-bottom:8px;
      color:var(--text-secondary);
      font-size:12px;
      font-weight:600;
      text-transform:uppercase;
      letter-spacing:0.5px;
    }
    .picker { position:absolute; z-index:20; max-height:260px; overflow:auto; min-width:260px; border:1px solid var(--strong-line); border-radius:8px; background:var(--panel); box-shadow:0 12px 30px color-mix(in srgb, #000 18%, transparent); }
    .picker-row { display:flex; align-items:center; justify-content:space-between; gap:8px; padding:7px 8px; border-bottom:1px solid var(--line); cursor:pointer; }
    .picker-row:last-child { border-bottom:0; }
    .picker-row:hover { background:var(--row-alt); }
    .picker-value { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; word-break:break-all; }
    .badge {
      display:inline-flex;
      align-items:center;
      padding:6px 12px;
      border-radius:20px;
      font-size:12px;
      font-weight:600;
      gap:6px;
    }

    .badge-success {
      background:var(--success-container);
      color:var(--success);
    }

    .badge-error {
      background:var(--error-container);
      color:var(--error);
    }

    .badge-primary {
      background:var(--primary-container);
      color:var(--primary);
    }

    .status-card {
      background:linear-gradient(135deg, var(--primary-container) 0%, var(--surface) 100%);
      border-left:4px solid var(--primary);
    }

    .status-content {
      display:grid;
      grid-template-columns:repeat(auto-fit, minmax(300px, 1fr));
      gap:20px;
    }

    .status-item {
      display:flex;
      flex-direction:column;
      gap:8px;
    }

    .status-label {
      font-size:12px;
      font-weight:600;
      text-transform:uppercase;
      letter-spacing:0.5px;
      color:var(--text-secondary);
    }

    .status-value {
      font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
      font-size:14px;
      color:var(--text);
      background:var(--surface);
      padding:12px 16px;
      border-radius:var(--radius-sm);
      border:1px solid var(--outline-variant);
    }

    .loading {
      display:inline-flex;
      align-items:center;
      gap:8px;
      color:var(--text-secondary);
      font-size:14px;
    }

    .loading-spinner {
      width:20px;
      height:20px;
      border:2px solid var(--outline-variant);
      border-top-color:var(--primary);
      border-radius:50%;
      animation:spin 1s linear infinite;
    }

    @keyframes spin {
      to {
        transform:rotate(360deg);
      }
    }

    .empty-state {
      text-align:center;
      padding:48px 24px;
      color:var(--text-secondary);
    }

    .empty-state-icon {
      font-size:48px;
      margin-bottom:16px;
      opacity:0.5;
    }

    .empty-state-title {
      font-size:16px;
      font-weight:600;
      margin-bottom:8px;
      color:var(--text);
    }

    .empty-state-text {
      font-size:14px;
      max-width:400px;
      margin:0 auto;
    }

    @keyframes fadeIn {
      from {
        opacity:0;
        transform:translateY(10px);
      }
      to {
        opacity:1;
        transform:translateY(0);
      }
    }

    .animate-in {
      animation:fadeIn 0.3s ease-out forwards;
    }

    @media (max-width: 1200px) {
      .grid-4 { grid-template-columns:repeat(2, 1fr); }
    }

    @media (max-width: 900px) {
      .grid { grid-template-columns:1fr; }
      .span-1,.span-2,.span-3,.span-4,.span-5,.span-6,.span-12 { grid-column:span 1; }
      header {
        align-items:flex-start;
        flex-direction:column;
        gap:16px;
      }
      .toolbar {
        width:100%;
        justify-content:flex-end;
      }
      table {
        display:block;
        overflow:auto;
      }
      details.config-row > summary {
        grid-template-columns:1fr;
        gap:12px;
      }
      .section-header {
        flex-direction:column;
        align-items:flex-start;
      }
    }
  </style>
</head>
<body>
  <header>
    <h1>API Relay Admin</h1>
    <div class="toolbar">
      <button id="showConfig" class="btn btn-text">配置</button>
      <button id="showUsage" class="btn btn-text">Token 统计</button>
      <button id="reload" class="btn btn-outline">刷新</button>
      <button class="btn btn-primary" id="save">保存配置</button>
    </div>
  </header>
  <main>
    <div id="configView">
      <section>
        <h2>状态</h2>
        <div class="panel status-card">
          <div class="row">
            <div id="status" class="status">加载中...</div>
            <div class="status-content">
              <div class="status-item">
                <span class="status-label">OpenAI Chat Base URL</span>
                <div class="status-value" id="openaiBaseUrl"></div>
              </div>
              <div class="status-item">
                <span class="status-label">OpenAI Responses URL</span>
                <div class="status-value" id="responsesBaseUrl"></div>
              </div>
              <div class="status-item">
                <span class="status-label">Anthropic Base URL</span>
                <div class="status-value" id="anthropicBaseUrl"></div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section>
        <h2>模型别名</h2>
        <div class="panel">
          <div class="row toolbar"><button id="addModel">新增模型</button></div>
          <div id="models"></div>
        </div>
      </section>

      <section>
        <h2>上游订阅</h2>
        <div class="panel">
          <div class="row toolbar">
            <select id="providerPreset" style="max-width:260px">
              <option value="custom">自定义</option>
              <option value="opencode-go">opencode go</option>
              <option value="minimax">Minimax</option>
            </select>
            <button id="addProvider">新增上游</button>
          </div>
          <div id="providers"></div>
        </div>
      </section>

      <section>
        <h2>API Keys</h2>
        <div class="panel">
          <div class="row toolbar">
            <input id="newKeyName" style="max-width:260px" placeholder="用途名称，例如 MacBook / Cherry Studio">
            <button id="addKey">新建 API key</button>
          </div>
          <table>
            <thead><tr><th>名称</th><th>Key</th><th>启用</th><th>创建时间</th><th></th></tr></thead>
            <tbody id="keys"></tbody>
          </table>
        </div>
      </section>
    </div>

    <div id="usageView" hidden>
      <section>
        <h2>Token 统计</h2>
        <div class="panel">
          <div class="row grid">
            <div class="span-2"><label>API key</label><select id="usageFilterApi"></select></div>
            <div class="span-2"><label>模型别名</label><select id="usageFilterAlias"></select></div>
            <div class="span-2"><label>真实模型</label><select id="usageFilterUpstreamModel"></select></div>
            <div class="span-2"><label>上游</label><select id="usageFilterProvider"></select></div>
            <div class="span-2"><label>协议</label><select id="usageFilterProtocol"></select></div>
            <div class="span-2"><label>聚合方式</label><select id="usageGroupBy"><option value="model_alias">模型别名</option><option value="upstream_model">真实模型</option><option value="provider">上游</option><option value="api_key_label">API key</option><option value="protocol">协议</option><option value="day">日期</option></select></div>
          </div>
          <div class="row" id="usageSummary"></div>
          <table>
            <thead><tr><th>分组</th><th>请求</th><th>输入</th><th>输出</th><th>缓存写入</th><th>缓存读取</th><th>缓存总量</th><th>总量</th></tr></thead>
            <tbody id="usageGroups"></tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>请求明细</h2>
        <div class="panel">
          <table>
            <thead><tr><th>时间</th><th>API key</th><th>模型别名</th><th>真实模型</th><th>上游</th><th>协议</th><th>状态</th><th>输入</th><th>输出</th><th>缓存写入</th><th>缓存读取</th><th>缓存总量</th><th>总量</th></tr></thead>
            <tbody id="usageRecords"></tbody>
          </table>
        </div>
      </section>
    </div>
  </main>
  <div id="modelNamePicker" class="picker" hidden></div>
  <datalist id="thinkFieldPresets"></datalist>
  <datalist id="thinkEffortFieldPresets"></datalist>
  <datalist id="thinkEffortPresets"></datalist>

  <script>
    let config = null;
    let activeModelNameInput = null;
    const removedModelNamePresets = new Set();
    const ADMIN_BASE = location.pathname.endsWith('/') ? location.pathname.slice(0, -1) : location.pathname;
    // A page opened as http://user:password@host/admin cannot use relative
    // fetch URLs in Chromium: the inherited document URL contains credentials.
    // Build credential-free absolute URLs while keeping the configured prefix.
    const adminUrl = (path) => `${location.origin}${ADMIN_BASE}${path}`;
    const adminAuthHeaders = (() => {
      try {
        const pageUrl = new URL(document.URL);
        if (!pageUrl.username && !pageUrl.password) return {};
        return { Authorization: `Basic ${btoa(`${decodeURIComponent(pageUrl.username)}:${decodeURIComponent(pageUrl.password)}`)}` };
      } catch (_) {
        return {};
      }
    })();
    const adminFetch = (path, options = {}) => fetch(adminUrl(path), {
      ...options,
      headers: { ...adminAuthHeaders, ...(options.headers || {}) }
    });
    const $ = (id) => document.getElementById(id);
    const PUBLIC_BASE = ADMIN_BASE.endsWith('/admin') ? ADMIN_BASE.slice(0, -6) : ADMIN_BASE;
    $('openaiBaseUrl').textContent = `${location.origin}${PUBLIC_BASE}/v1`;
    $('responsesBaseUrl').textContent = `${location.origin}${PUBLIC_BASE}/v1/responses`;
    $('anthropicBaseUrl').textContent = `${location.origin}${PUBLIC_BASE}`;
    const setStatus = (text, cls='') => { $('status').className = 'status ' + cls; $('status').textContent = text; };
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const nowId = (prefix) => prefix + '_' + Math.random().toString(16).slice(2, 8);
    const PROVIDER_PRESETS = {
      custom: {
        name: () => nowId('provider'),
        provider: { preset: 'custom', type: 'openai', transport: 'urllib', base_url: '', api_key: '', headers: {} }
      },
      'opencode-go': {
        name: () => 'opencode-go',
        provider: {
          preset: 'opencode-go',
          type: 'openai',
          transport: 'curl',
          base_url: 'https://opencode.ai/zen/go/v1',
          api_key: '',
          headers: {}
        }
      },
      minimax: {
        name: () => 'Minimax',
        provider: {
          preset: 'minimax',
          type: 'openai',
          transport: 'curl',
          base_url: 'https://api.minimaxi.com/v1',
          api_key: '',
          headers: {}
        }
      }
    };
    const THINK_FIELD_PRESETS = ['think', 'thinking', 'reasoning', 'enable_thinking'];
    const THINK_EFFORT_FIELD_PRESETS = ['reasoning_effort', 'thinking_effort', 'think_effort', 'thinking.effort'];
    const BASE_THINK_EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max'];
    const TOKEN_FIELDS = ['input_tokens', 'output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'cache_tokens', 'total_tokens'];
    function providerProtocolName(providerName) {
      const type = (config.providers?.[providerName]?.type || 'openai');
      if (type === 'anthropic') return 'Anthropic';
      if (type === 'responses') return 'OpenAI Responses';
      return 'OpenAI compatible';
    }
    function fmtInt(value) { return Number(value || 0).toLocaleString(); }
    function showView(name) {
      $('configView').hidden = name !== 'config';
      $('usageView').hidden = name !== 'usage';
      $('save').hidden = name !== 'config';
      if (name === 'usage') renderUsage();
    }
    function uniqueOptions(records, field, allLabel='全部') {
      const values = [...new Set(records.map(item => item[field]).filter(Boolean))].sort();
      return `<option value="">${esc(allLabel)}</option>` + values.map(value => `<option value="${esc(value)}">${esc(value)}</option>`).join('');
    }
    function providerOptions(selected) {
      return Object.keys(config.providers || {}).sort().map(name => `<option value="${esc(name)}" ${name === selected ? 'selected' : ''}>${esc(name)}</option>`).join('');
    }
    function providerPresetOptions(selected) {
      const values = [...new Set(['custom', ...Object.keys(PROVIDER_PRESETS), selected].filter(Boolean))].sort();
      return values.map(value => `<option value="${esc(value)}" ${value === selected ? 'selected' : ''}>${esc(value)}</option>`).join('');
    }
    function modelNamePresets() {
      return [...new Set(config.model_name_presets || [])].sort();
    }
    function thinkEffortPresets() {
      return [...new Set([...BASE_THINK_EFFORTS, ...(config.think_effort_presets || [])])];
    }
    function optionList(values, selected) {
      return values.map(value => `<option value="${esc(value)}" ${value === selected ? 'selected' : ''}>${esc(value)}</option>`).join('');
    }
    function renderDatalists() {
      $('thinkFieldPresets').innerHTML = THINK_FIELD_PRESETS.map(value => `<option value="${esc(value)}"></option>`).join('');
      $('thinkEffortFieldPresets').innerHTML = THINK_EFFORT_FIELD_PRESETS.map(value => `<option value="${esc(value)}"></option>`).join('');
      $('thinkEffortPresets').innerHTML = thinkEffortPresets().map(value => `<option value="${esc(value)}"></option>`).join('');
    }
    function showModelNamePicker(input) {
      activeModelNameInput = input;
      const picker = $('modelNamePicker');
      const values = modelNamePresets();
      if (!values.length) {
        picker.hidden = true;
        return;
      }
      const query = input.value || '';
      const visible = values.filter(value => !query || value.includes(query));
      if (!visible.length) {
        picker.hidden = true;
        return;
      }
      picker.innerHTML = visible.map(value => `
        <div class="picker-row" data-pick-model-name="${esc(value)}">
          <span class="picker-value">${esc(value)}</span>
          <button class="danger icon" data-remove-model-name="${esc(value)}" title="删除">-</button>
        </div>`).join('');
      const rect = input.getBoundingClientRect();
      picker.style.left = `${rect.left + window.scrollX}px`;
      picker.style.top = `${rect.bottom + window.scrollY + 4}px`;
      picker.style.width = `${Math.max(rect.width, 320)}px`;
      picker.hidden = false;
    }
    function hideModelNamePickerSoon() {
      setTimeout(() => { $('modelNamePicker').hidden = true; }, 160);
    }
    function renderKeys() {
      const rows = Object.entries(config.api_keys || {}).sort((a,b) => (a[1].name || a[0]).localeCompare(b[1].name || b[0]));
      $('keys').innerHTML = rows.map(([key, item]) => {
        return `<tr>
          <td><input data-key-name="${esc(key)}" value="${esc(item.name || '')}"></td>
          <td class="key">${esc(key)}</td>
          <td><input type="checkbox" data-key-enabled="${esc(key)}" ${item.enabled !== false ? 'checked' : ''}></td>
          <td class="muted">${esc(item.created_at || '')}</td>
          <td><button class="danger" data-delete-key="${esc(key)}">删除</button></td>
        </tr>`;
      }).join('');
    }
    function renderProviders() {
      const names = Object.keys(config.providers || {}).sort();
      $('providers').innerHTML = names.map(name => {
        const p = config.providers[name] || {};
        return `<details class="row config-row provider-row" data-provider-row="${esc(name)}">
          <summary>
            <span class="summary-main">${esc(name)}</span>
            <span class="summary-pill">${esc(p.type === 'anthropic' ? 'Anthropic' : (p.type === 'responses' ? 'OpenAI Responses' : 'OpenAI compatible'))}</span>
            <span class="summary-pill">${esc(p.transport || 'urllib')}</span>
            <span class="summary-pill">${esc(p.base_url || '未设置 Base URL')}</span>
            <span class="summary-pill">${esc(p.preset || 'custom')}</span>
          </summary>
          <div class="details-body grid">
            <div class="span-2"><label>名称</label><input data-provider-field="name" value="${esc(name)}"></div>
            <div class="span-2"><label>协议</label><select data-provider-field="type"><option value="openai" ${p.type !== 'anthropic' && p.type !== 'responses' ? 'selected' : ''}>OpenAI compatible</option><option value="anthropic" ${p.type === 'anthropic' ? 'selected' : ''}>Anthropic</option><option value="responses" ${p.type === 'responses' ? 'selected' : ''}>OpenAI Responses</option></select></div>
            <div class="span-2"><label>Transport</label><select data-provider-field="transport"><option value="urllib" ${p.transport !== 'curl' ? 'selected' : ''}>urllib</option><option value="curl" ${p.transport === 'curl' ? 'selected' : ''}>curl</option></select></div>
            <div class="span-2"><label>Preset</label><select data-provider-field="preset">${providerPresetOptions(p.preset || 'custom')}</select></div>
            <div class="span-3"><label>Base URL</label><input data-provider-field="base_url" value="${esc(p.base_url || '')}" placeholder="https://api.example.com/v1"></div>
            <div class="span-3"><label>上游 API key</label><input data-provider-field="api_key" value="${esc(p.api_key || '')}"></div>
            <div class="span-12"><label>额外 Headers JSON</label><textarea data-provider-field="headers">${esc(JSON.stringify(p.headers || {}, null, 2))}</textarea></div>
            <div class="span-12 toolbar"><button class="danger" data-delete-provider="${esc(name)}">删除上游</button></div>
          </div>
        </details>`;
      }).join('');
    }
    function renderModels() {
      const names = Object.keys(config.models || {}).sort();
      $('models').innerHTML = names.map(alias => {
        const m = config.models[alias] || {};
        const selectedProvider = m.provider || config.default_provider || '';
        const think = m.think || {};
        const thinkMode = think.mode || (think.enabled === true ? 'on' : 'default');
        const thinkActive = thinkMode === 'on' || thinkMode === 'off';
        const thinkField = think.field || 'think';
        const thinkEffortField = think.effort_field || 'reasoning_effort';
        const thinkEffort = think.effort || '';
        return `<details class="row config-row model-row" data-model-row="${esc(alias)}">
          <summary>
            <span class="summary-main">${esc(alias)}</span>
            <span class="badge ${m.enabled !== false ? 'badge-success' : 'badge-error'}">${m.enabled !== false ? '启用' : '停用'}</span>
            <span class="summary-pill">${esc(selectedProvider || '未选择上游')}</span>
            <span class="summary-pill">${esc(m.model || '未设置真实模型名')}</span>
          </summary>
          <div class="details-body grid">
            <div class="span-2"><label>别名</label><input data-model-field="alias" value="${esc(alias)}"></div>
            <div class="span-2"><label>启用</label><select data-model-field="enabled"><option value="true" ${m.enabled !== false ? 'selected' : ''}>启用</option><option value="false" ${m.enabled === false ? 'selected' : ''}>停用</option></select></div>
            <div class="span-3"><label>上游</label><select data-model-field="provider">${providerOptions(selectedProvider)}</select><div class="hint" data-model-provider-protocol>${esc(providerProtocolName(selectedProvider))}</div></div>
            <div class="span-3"><label>真实模型名</label><input data-model-field="model" autocomplete="off" value="${esc(m.model || '')}"></div>
            <div class="span-2"><label>Think</label><select data-model-field="think_mode"><option value="default" ${thinkMode === 'default' ? 'selected' : ''}>默认（不预送）</option><option value="on" ${thinkMode === 'on' ? 'selected' : ''}>开（发 on）</option><option value="off" ${thinkMode === 'off' ? 'selected' : ''}>关（发 off）</option></select></div>
            <div class="span-3"><label>开关字段</label><input data-model-field="think_field" data-think-dependent list="thinkFieldPresets" placeholder="think" value="${esc(thinkField)}" ${thinkActive ? '' : 'disabled'}></div>
            <div class="span-3"><label>Effort字段</label><input data-model-field="think_effort_field" data-think-on-dependent list="thinkEffortFieldPresets" placeholder="可空" value="${esc(thinkEffortField)}" ${thinkMode === 'on' ? '' : 'disabled'}></div>
            <div class="span-3"><label>Effort</label><input data-model-field="think_effort" data-think-on-dependent list="thinkEffortPresets" placeholder="可空" value="${esc(thinkEffort)}" ${thinkMode === 'on' ? '' : 'disabled'}></div>
            <div class="span-3"><label>&nbsp;</label><button class="danger" data-delete-model="${esc(alias)}">删除模型</button></div>
          </div>
        </details>`;
      }).join('');
    }
    function filteredUsageRecords() {
      const records = config.token_usage || [];
      const filters = {
        api_key_label: $('usageFilterApi')?.value || '',
        model_alias: $('usageFilterAlias')?.value || '',
        upstream_model: $('usageFilterUpstreamModel')?.value || '',
        provider: $('usageFilterProvider')?.value || '',
        protocol: $('usageFilterProtocol')?.value || ''
      };
      return records.filter(record => Object.entries(filters).every(([field, value]) => !value || record[field] === value));
    }
    function sumUsage(records) {
      const total = {requests: records.length};
      TOKEN_FIELDS.forEach(field => { total[field] = records.reduce((sum, record) => sum + Number(record[field] || 0), 0); });
      return total;
    }
    function renderUsageFilters() {
      const records = config.token_usage || [];
      const current = {
        api: $('usageFilterApi')?.value || '',
        alias: $('usageFilterAlias')?.value || '',
        upstreamModel: $('usageFilterUpstreamModel')?.value || '',
        provider: $('usageFilterProvider')?.value || '',
        protocol: $('usageFilterProtocol')?.value || ''
      };
      $('usageFilterApi').innerHTML = uniqueOptions(records, 'api_key_label');
      $('usageFilterAlias').innerHTML = uniqueOptions(records, 'model_alias');
      $('usageFilterUpstreamModel').innerHTML = uniqueOptions(records, 'upstream_model');
      $('usageFilterProvider').innerHTML = uniqueOptions(records, 'provider');
      $('usageFilterProtocol').innerHTML = uniqueOptions(records, 'protocol');
      $('usageFilterApi').value = current.api;
      $('usageFilterAlias').value = current.alias;
      $('usageFilterUpstreamModel').value = current.upstreamModel;
      $('usageFilterProvider').value = current.provider;
      $('usageFilterProtocol').value = current.protocol;
    }
    function renderUsage() {
      if (!config) return;
      config.token_usage = config.token_usage || [];
      renderUsageFilters();
      const records = filteredUsageRecords();
      const totals = sumUsage(records);
      $('usageSummary').innerHTML = `
        <div class="toolbar">
          <span>请求 ${fmtInt(totals.requests)}</span>
          <span>输入 ${fmtInt(totals.input_tokens)}</span>
          <span>输出 ${fmtInt(totals.output_tokens)}</span>
          <span>缓存写入 ${fmtInt(totals.cache_creation_input_tokens)}</span>
          <span>缓存读取 ${fmtInt(totals.cache_read_input_tokens)}</span>
          <span>缓存总量 ${fmtInt(totals.cache_tokens)}</span>
          <span>总量 ${fmtInt(totals.total_tokens)}</span>
        </div>`;
      const groupBy = $('usageGroupBy').value || 'model_alias';
      const groups = {};
      records.forEach(record => {
        const key = groupBy === 'day' ? String(record.created_at || '').slice(0, 10) : (record[groupBy] || '未记录');
        groups[key] = groups[key] || [];
        groups[key].push(record);
      });
      $('usageGroups').innerHTML = Object.entries(groups).sort((a,b) => b[1].length - a[1].length).map(([group, items]) => {
        const t = sumUsage(items);
        return `<tr><td>${esc(group)}</td><td>${fmtInt(t.requests)}</td><td>${fmtInt(t.input_tokens)}</td><td>${fmtInt(t.output_tokens)}</td><td>${fmtInt(t.cache_creation_input_tokens)}</td><td>${fmtInt(t.cache_read_input_tokens)}</td><td>${fmtInt(t.cache_tokens)}</td><td>${fmtInt(t.total_tokens)}</td></tr>`;
      }).join('') || '<tr><td colspan="8" class="muted">暂无 token 记录</td></tr>';
      $('usageRecords').innerHTML = records.slice().reverse().slice(0, 500).map(record => `
        <tr>
          <td class="muted">${esc(record.created_at || '')}</td>
          <td>${esc(record.api_key_name || '')}<div class="muted key">${esc(record.api_key_masked || '')}</div></td>
          <td>${esc(record.model_alias || '')}</td>
          <td>${esc(record.upstream_model || '')}</td>
          <td>${esc(record.provider || '')}</td>
          <td>${esc(record.protocol || '')}</td>
          <td>${esc(record.status || '')}</td>
          <td>${fmtInt(record.input_tokens)}</td>
          <td>${fmtInt(record.output_tokens)}</td>
          <td>${fmtInt(record.cache_creation_input_tokens)}</td>
          <td>${fmtInt(record.cache_read_input_tokens)}</td>
          <td>${fmtInt(record.cache_tokens)}</td>
          <td>${fmtInt(record.total_tokens)}</td>
        </tr>`).join('') || '<tr><td colspan="13" class="muted">暂无 token 记录</td></tr>';
    }
    function render() {
      config.api_keys = config.api_keys || {};
      config.providers = config.providers || {};
      config.models = config.models || {};
      config.model_name_presets = config.model_name_presets || [];
      config.think_effort_presets = config.think_effort_presets || [];
      config.token_usage = config.token_usage || [];
      renderDatalists();
      renderKeys(); renderProviders(); renderModels();
      if (!$('usageView').hidden) renderUsage();
    }
    async function loadConfig() {
      const res = await adminFetch('/config');
      if (!res.ok) throw new Error(await res.text());
      config = await res.json();
      render();
      setStatus('已加载。配置保存后立即生效。', 'ok');
    }
    function collectConfig() {
      document.querySelectorAll('[data-key-name]').forEach(input => { config.api_keys[input.dataset.keyName].name = input.value.trim(); });
      document.querySelectorAll('[data-key-enabled]').forEach(input => { config.api_keys[input.dataset.keyEnabled].enabled = input.checked; });

      const providers = {};
      document.querySelectorAll('[data-provider-row]').forEach(row => {
        const oldName = row.dataset.providerRow;
        const name = row.querySelector('[data-provider-field="name"]').value.trim();
        if (!name) return;
        let headers = {};
        const rawHeaders = row.querySelector('[data-provider-field="headers"]').value.trim();
        if (rawHeaders) headers = JSON.parse(rawHeaders);
        providers[name] = {
          preset: row.querySelector('[data-provider-field="preset"]').value.trim() || 'custom',
          type: row.querySelector('[data-provider-field="type"]').value,
          transport: row.querySelector('[data-provider-field="transport"]').value,
          base_url: row.querySelector('[data-provider-field="base_url"]').value.trim(),
          api_key: row.querySelector('[data-provider-field="api_key"]').value.trim(),
          headers
        };
        if (config.default_provider === oldName) config.default_provider = name;
      });
      config.providers = providers;
      if (!config.default_provider || !config.providers[config.default_provider]) config.default_provider = Object.keys(config.providers)[0] || '';

      const models = {};
      const modelNamePresets = [...(config.model_name_presets || [])];
      const thinkEffortPresetsNext = [...thinkEffortPresets()];
      document.querySelectorAll('[data-model-row]').forEach(row => {
        const alias = row.querySelector('[data-model-field="alias"]').value.trim();
        if (!alias) return;
        const modelName = row.querySelector('[data-model-field="model"]').value.trim();
        const thinkMode = row.querySelector('[data-model-field="think_mode"]').value;
        const thinkEffort = row.querySelector('[data-model-field="think_effort"]').value.trim();
        if (modelName && !removedModelNamePresets.has(modelName) && !modelNamePresets.includes(modelName)) modelNamePresets.push(modelName);
        if (thinkMode === 'on' && thinkEffort && !thinkEffortPresetsNext.includes(thinkEffort)) thinkEffortPresetsNext.push(thinkEffort);
        models[alias] = {
          enabled: row.querySelector('[data-model-field="enabled"]').value === 'true',
          provider: row.querySelector('[data-model-field="provider"]').value,
          model: modelName,
          think: {
            mode: thinkMode,
            field: row.querySelector('[data-model-field="think_field"]').value.trim() || 'think',
            on_value: 'on',
            off_value: 'off',
            effort_field: row.querySelector('[data-model-field="think_effort_field"]').value.trim() || 'reasoning_effort',
            effort: thinkEffort
          }
        };
      });
      config.models = models;
      config.model_name_presets = modelNamePresets;
      config.think_effort_presets = thinkEffortPresetsNext;
      return config;
    }
    async function saveConfig() {
      try {
        const next = collectConfig();
        const res = await adminFetch('/config', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(next) });
        if (!res.ok) throw new Error(await res.text());
        config = await res.json();
        render();
        setStatus('保存成功。', 'ok');
        const btn = $('save');
        const originalText = btn.textContent;
        btn.textContent = '已保存 ✓';
        btn.style.background = 'var(--success)';
        setTimeout(() => {
          btn.textContent = originalText;
          btn.style.background = '';
        }, 2000);
      } catch (err) { setStatus('保存失败：' + err.message, 'danger-text'); }
    }
    $('reload').onclick = () => loadConfig().catch(err => setStatus('加载失败：' + err.message, 'danger-text'));
    $('save').onclick = saveConfig;
    $('showConfig').onclick = () => showView('config');
    $('showUsage').onclick = () => showView('usage');
    $('addKey').onclick = async () => {
      const name = $('newKeyName').value.trim() || '未命名';
      const res = await adminFetch('/api-keys', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name}) });
      if (!res.ok) return setStatus('新建失败：' + await res.text(), 'danger-text');
      config = await res.json(); $('newKeyName').value = ''; render(); setStatus('新 key 已创建。', 'ok');
    };
    $('addProvider').onclick = () => {
      const presetKey = $('providerPreset').value || 'custom';
      const preset = PROVIDER_PRESETS[presetKey] || PROVIDER_PRESETS.custom;
      let name = preset.name();
      if (config.providers[name]) name = `${name}-${Math.random().toString(16).slice(2, 6)}`;
      config.providers[name] = JSON.parse(JSON.stringify(preset.provider));
      if (!config.default_provider) config.default_provider = name;
      render();
      setStatus(`已新增上游：${name}。填入 API key 后点击保存配置。`, 'ok');
    };
    $('addModel').onclick = () => { config.models[nowId('model')] = {enabled:true, provider:config.default_provider || Object.keys(config.providers)[0] || '', model:''}; render(); };
    document.addEventListener('click', async (event) => {
      const pickedModelName = event.target.closest('[data-pick-model-name]')?.dataset.pickModelName;
      const removeModelName = event.target.dataset.removeModelName;
      if (removeModelName) {
        event.stopPropagation();
        removedModelNamePresets.add(removeModelName);
        config.model_name_presets = (config.model_name_presets || []).filter(value => value !== removeModelName);
        if (activeModelNameInput) showModelNamePicker(activeModelNameInput);
        setStatus('已从候选列表移除，点击保存配置后生效。', 'ok');
        return;
      }
      if (pickedModelName && activeModelNameInput) {
        activeModelNameInput.value = pickedModelName;
        $('modelNamePicker').hidden = true;
        return;
      }
      const key = event.target.dataset.deleteKey;
      const provider = event.target.dataset.deleteProvider;
      const model = event.target.dataset.deleteModel;
      if (key && confirm('删除这个 API key？')) {
        const res = await adminFetch('/api-keys/delete', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({key}) });
        config = await res.json(); render(); setStatus('已删除 key。', 'ok');
      }
      if (provider && confirm('删除这个上游？')) { delete config.providers[provider]; render(); }
      if (model && confirm('删除这个模型别名？')) { delete config.models[model]; render(); setStatus('已删除模型，点击保存配置后生效。', 'ok'); }
    });
    document.addEventListener('change', (event) => {
      if (event.target.dataset.modelField === 'provider') {
        const protocol = event.target.closest('[data-model-row]')?.querySelector('[data-model-provider-protocol]');
        if (protocol) protocol.textContent = `协议跟随上游：${providerProtocolName(event.target.value)}`;
      }
      if (event.target.dataset.modelField === 'think_mode') {
        const mode = event.target.value;
        event.target.closest('[data-model-row]')?.querySelectorAll('[data-think-dependent]').forEach(input => { input.disabled = mode === 'default'; });
        event.target.closest('[data-model-row]')?.querySelectorAll('[data-think-on-dependent]').forEach(input => { input.disabled = mode !== 'on'; });
      }
      if (event.target.id?.startsWith('usageFilter') || event.target.id === 'usageGroupBy') renderUsage();
    });
    document.addEventListener('focusin', (event) => {
      if (event.target.dataset.modelField === 'model') showModelNamePicker(event.target);
    });
    document.addEventListener('focusout', (event) => {
      if (event.target.dataset.modelField === 'model') hideModelNamePickerSoon();
    });
    document.addEventListener('input', (event) => {
      if (event.target.dataset.modelField === 'model') showModelNamePicker(event.target);
    });
    $('modelNamePicker').addEventListener('mousedown', (event) => event.preventDefault());
    loadConfig().catch(err => setStatus('加载失败：' + err.message, 'danger-text'));
  </script>
</body>
</html>
"""


def utc_now():
    return datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def json_bytes(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def normalize_base_url(base_url):
    return (base_url or "").rstrip("/")


def target_url_for(base_url, request_path):
    base = normalize_base_url(base_url)
    base_path = urllib.parse.urlsplit(base).path.rstrip("/")
    parsed_path = urllib.parse.urlsplit(request_path)
    path = parsed_path.path
    if path.startswith("/anthropic/"):
        path = path[len("/anthropic"):]
    query = ("?" + parsed_path.query) if parsed_path.query else ""

    if path.startswith("/v1/") and base_path.endswith("/v1"):
        return base + path[3:] + query
    if path == "/v1" and base_path.endswith("/v1"):
        return base + query
    return base + path + query


def upstream_path_for_format(request_path, upstream_format, converting=False):
    if not converting:
        return request_path
    parsed = urllib.parse.urlsplit(request_path)
    query = ("?" + parsed.query) if parsed.query else ""
    if upstream_format == "anthropic":
        return "/v1/messages" + query
    if upstream_format == "responses":
        return "/v1/responses" + query
    return "/v1/chat/completions" + query


def bearer_token(header_value):
    if not header_value:
        return ""
    parts = header_value.strip().split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return ""


def mask_api_key(api_key):
    if not api_key:
        return ""
    if len(api_key) <= 12:
        return api_key[:3] + "..." + api_key[-3:]
    return api_key[:10] + "..." + api_key[-6:]


def public_model_entry(model_id):
    now = int(time.time())
    return {
        "id": model_id,
        "object": "model",
        "created": now,
        "owned_by": "api-relay",
    }


def default_usage():
    return {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "cache_tokens": 0,
        "total_tokens": 0,
    }


def normalize_api_key_record(name, enabled=True):
    return {
        "name": name,
        "enabled": enabled,
        "created_at": utc_now(),
    }


def unique_strings(values):
    seen = set()
    result = []
    for value in values:
        if not isinstance(value, str) or not value:
            continue
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def normalize_config(raw):
    config = dict(DEFAULT_CONFIG)
    config.update(raw or {})
    has_model_name_presets = isinstance(raw, dict) and "model_name_presets" in raw
    config["providers"] = config.get("providers") or {}
    config["models"] = config.get("models") or {}
    config["api_keys"] = config.get("api_keys") or {}
    config["model_name_presets"] = unique_strings(config.get("model_name_presets") or [])
    config["think_effort_presets"] = unique_strings(config.get("think_effort_presets") or DEFAULT_CONFIG["think_effort_presets"])
    token_usage = config.get("token_usage") if isinstance(config.get("token_usage"), list) else []
    normalized_usage = []
    for item in token_usage[-MAX_TOKEN_USAGE_RECORDS:]:
        if not isinstance(item, dict):
            continue
        record = dict(item)
        record.setdefault("id", secrets.token_hex(12))
        record.setdefault("created_at", utc_now())
        record.setdefault("api_key", "")
        record.setdefault("api_key_name", "")
        record.setdefault("api_key_masked", mask_api_key(record.get("api_key", "")))
        record.setdefault("api_key_label", ((record.get("api_key_name") or "unnamed") + " (" + record.get("api_key_masked", "") + ")").strip())
        record.setdefault("model_alias", "")
        record.setdefault("upstream_model", "")
        record.setdefault("provider", "")
        record.setdefault("provider_type", "")
        record.setdefault("provider_base_url", "")
        record.setdefault("incoming_format", "")
        record.setdefault("upstream_format", "")
        record.setdefault("protocol", "")
        record.setdefault("status", "")
        record.setdefault("request_path", "")
        for field in TOKEN_COUNT_FIELDS:
            record[field] = int(record.get(field, 0) or 0)
        normalized_usage.append(record)
    config["token_usage"] = normalized_usage

    legacy_keys = [key for key in config.get("client_api_keys", []) if key]
    for index, key in enumerate(legacy_keys, start=1):
        config["api_keys"].setdefault(key, normalize_api_key_record(f"legacy-{index}"))

    for key, record in list(config["api_keys"].items()):
        if not isinstance(record, dict):
            record = normalize_api_key_record(str(record or "unnamed"))
        record.setdefault("name", "unnamed")
        record.setdefault("enabled", True)
        record.setdefault("created_at", utc_now())
        record.pop("usage", None)
        config["api_keys"][key] = record

    for provider in config["providers"].values():
        provider.setdefault("preset", "custom")
        provider.setdefault("type", "openai")
        if provider.get("type") not in {"openai", "anthropic", "responses"}:
            provider["type"] = "openai"
        provider.setdefault("transport", "urllib")
        provider.setdefault("headers", {})

    for model in config["models"].values():
        model.setdefault("enabled", True)
        model.pop("protocol", None)
        if model.get("model") and not has_model_name_presets:
            config["model_name_presets"] = unique_strings(config["model_name_presets"] + [model.get("model")])
        think = model.get("think") if isinstance(model.get("think"), dict) else {}
        mode = str(think.get("mode") or "").strip()
        if mode not in {"default", "on", "off"}:
            mode = "on" if think.get("enabled") is True else "default"
        legacy_enabled = "enabled" in think
        effort_field = str(think.get("effort_field") or "").strip()
        if not effort_field and legacy_enabled and think.get("enabled") is True:
            effort_field = str(think.get("field") or "reasoning_effort").strip()
        think = {
            "mode": mode,
            "field": str(think.get("field") or "think").strip() or "think",
            "on_value": str(think.get("on_value") or "on").strip() or "on",
            "off_value": str(think.get("off_value") or "off").strip() or "off",
            "effort_field": effort_field or "reasoning_effort",
            "effort": str(think.get("effort") or "").strip(),
        }
        if think["mode"] == "on" and think["effort"]:
            config["think_effort_presets"] = unique_strings(config["think_effort_presets"] + [think["effort"]])
        model["think"] = think

    config["client_api_keys"] = list(config["api_keys"].keys())
    return config


def _provider_type(config, provider_name):
    provider = (config.get("providers") or {}).get(provider_name or "")
    return (provider or {}).get("type", "openai")


def load_config(path):
    with open(path, "r", encoding="utf-8") as handle:
        return normalize_config(json.load(handle))


def write_config(path, config):
    normalized = normalize_config(config)
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, temp_path = tempfile.mkstemp(prefix=".config.", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(normalized, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    return normalized


def extract_usage(protocol, body, content_type):
    if not body:
        return default_usage()
    usage = {}
    text = body.decode("utf-8", errors="ignore")
    candidates = []
    if "text/event-stream" in (content_type or ""):
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if not data or data == "[DONE]":
                continue
            try:
                candidates.append(json.loads(data))
            except json.JSONDecodeError:
                pass
    else:
        try:
            candidates.append(json.loads(text))
        except json.JSONDecodeError:
            return default_usage()

    for payload in candidates:
        candidate = payload.get("usage") if isinstance(payload, dict) else None
        if not isinstance(candidate, dict):
            continue
        if protocol == "anthropic":
            input_tokens = candidate.get("input_tokens", 0) or 0
            output_tokens = candidate.get("output_tokens", 0) or 0
            cache_creation_input_tokens = candidate.get("cache_creation_input_tokens", 0) or 0
            cache_read_input_tokens = candidate.get("cache_read_input_tokens", 0) or 0
            cache_tokens = cache_creation_input_tokens + cache_read_input_tokens
            total_tokens = input_tokens + output_tokens + cache_tokens
        else:
            input_tokens = candidate.get("prompt_tokens", candidate.get("input_tokens", 0)) or 0
            output_tokens = candidate.get("completion_tokens", candidate.get("output_tokens", 0)) or 0
            prompt_details = candidate.get("prompt_tokens_details") if isinstance(candidate.get("prompt_tokens_details"), dict) else {}
            cache_creation_input_tokens = prompt_details.get("cache_creation_tokens", prompt_details.get("cache_creation_input_tokens", 0)) or 0
            cache_read_input_tokens = prompt_details.get("cached_tokens", prompt_details.get("cache_read_input_tokens", 0)) or 0
            cache_tokens = cache_creation_input_tokens + cache_read_input_tokens
            total_tokens = candidate.get("total_tokens", input_tokens + output_tokens) or 0
        usage = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cache_creation_input_tokens": cache_creation_input_tokens,
            "cache_read_input_tokens": cache_read_input_tokens,
            "cache_tokens": cache_tokens,
            "total_tokens": total_tokens,
        }
    base_usage = default_usage()
    base_usage.update({k: usage.get(k, base_usage[k]) for k in base_usage})
    return base_usage


def request_format(path):
    parsed_path = urllib.parse.urlsplit(path).path
    if parsed_path.startswith("/anthropic/") or parsed_path == "/v1/messages":
        return "anthropic"
    if parsed_path == "/v1/responses":
        return "responses"
    return "openai"


def request_protocol(path):
    return request_format(path)


def summarize_payload(payload):
    if not isinstance(payload, dict):
        return {}
    summary = {
        "keys": sorted(payload.keys()),
        "model": payload.get("model"),
        "stream": payload.get("stream"),
    }
    for key in (
        "max_tokens",
        "max_completion_tokens",
        "temperature",
        "top_p",
        "presence_penalty",
        "frequency_penalty",
        "n",
    ):
        if key in payload:
            value = payload.get(key)
            summary[key] = {"type": type(value).__name__, "value": value}
    messages = payload.get("messages")
    if isinstance(messages, list):
        roles = []
        content_shapes = []
        for message in messages[-8:]:
            if not isinstance(message, dict):
                roles.append(type(message).__name__)
                content_shapes.append(type(message).__name__)
                continue
            roles.append(message.get("role"))
            content = message.get("content")
            if isinstance(content, str):
                content_shapes.append({"type": "str", "len": len(content)})
            elif isinstance(content, list):
                content_shapes.append({
                    "type": "list",
                    "len": len(content),
                    "item_types": [
                        item.get("type") if isinstance(item, dict) else type(item).__name__
                        for item in content[:5]
                    ],
                })
            elif content is None:
                content_shapes.append({"type": "none"})
            else:
                content_shapes.append({"type": type(content).__name__})
        summary["message_count"] = len(messages)
        summary["last_roles"] = roles
        summary["last_content_shapes"] = content_shapes
    tools = payload.get("tools")
    if isinstance(tools, list):
        summary["tools_count"] = len(tools)
    return summary


def set_payload_field(payload, field_path, value):
    parts = [part for part in str(field_path or "").split(".") if part]
    if not parts:
        return
    target = payload
    for part in parts[:-1]:
        existing = target.get(part)
        if not isinstance(existing, dict):
            existing = {}
            target[part] = existing
        target = existing
    target[parts[-1]] = value


def apply_model_request_settings(payload, model_route):
    if not isinstance(payload, dict) or not isinstance(model_route, dict):
        return
    think = model_route.get("think") if isinstance(model_route.get("think"), dict) else {}
    mode = str(think.get("mode") or "").strip()
    if mode not in {"on", "off"}:
        if think.get("enabled") is True:
            mode = "on"
        else:
            return
    field = str(think.get("field") or "think").strip()
    if not field:
        return
    raw_value = think.get("on_value") if mode == "on" else think.get("off_value")
    value = str(raw_value or "").strip() or ("on" if mode == "on" else "off")
    set_payload_field(payload, field, value)

    if mode != "on":
        return
    effort_field = str(think.get("effort_field") or "reasoning_effort").strip()
    effort = str(think.get("effort") or "").strip()
    if not effort_field or not effort:
        return
    set_payload_field(payload, effort_field, effort)


def normalize_minimax_thinking(payload, provider, model_route=None):
    """Apply the Minimax preset after generic model think settings."""
    if not isinstance(payload, dict) or not isinstance(provider, dict):
        return
    preset = str(provider.get("preset") or "").strip().lower()
    base_url = str(provider.get("base_url") or "").strip().lower()
    if preset != "minimax" and "api.minimaxi.com" not in base_url:
        return
    think = model_route.get("think") if isinstance(model_route, dict) and isinstance(model_route.get("think"), dict) else {}
    mode = str(think.get("mode") or "").strip().lower()
    if mode not in {"default", "on", "off"}:
        mode = "on" if think.get("enabled") is True else "default"

    thinking = payload.get("thinking")
    client_value = None
    if isinstance(thinking, dict) and "type" in thinking:
        client_value = thinking.get("type")
    elif isinstance(thinking, dict) and any(key in thinking for key in ("effort", "budget")):
        client_value = "adaptive"
    elif "think" in payload:
        client_value = payload.get("think")
    elif "enable_thinking" in payload:
        client_value = payload.get("enable_thinking")
    elif str(payload.get("reasoning_effort") or "").strip():
        client_value = "adaptive"

    if mode == "on":
        target = "adaptive"
    elif mode == "off":
        target = "disabled"
    elif client_value is not None:
        value = str(client_value or "").strip().lower()
        target = "disabled" if value in {"disabled", "disable", "off", "false"} else "adaptive"
    else:
        return

    if not isinstance(thinking, dict):
        thinking = {}
        payload["thinking"] = thinking
    thinking["type"] = target
    thinking.pop("effort", None)
    thinking.pop("budget", None)
    # These generic switch fields are replaced by MiniMax's thinking.type.
    payload.pop("think", None)
    payload.pop("enable_thinking", None)
    payload.pop("reasoning_effort", None)


def stringify_content(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
                elif item.get("type") in {"input_text", "output_text", "text"} and isinstance(item.get("content"), str):
                    parts.append(item.get("content"))
            else:
                parts.append(str(item))
        return "\n".join(part for part in parts if part)
    return str(content)


def content_parts_for_openai(content):
    """Normalize content parts to OpenAI Chat Completions part types.

    Chat Completions uses ``text``/``image_url`` part types, while the Responses
    API uses ``input_text``/``input_image`` (user) and ``output_text``/
    ``output_image`` (assistant). All of those map to ``text``/``image_url``.
    String content is returned as-is.
    """
    if not isinstance(content, list):
        return content
    parts = []
    for part in content:
        if not isinstance(part, dict):
            parts.append(part)
            continue
        part_type = part.get("type")
        if part_type in {"input_text", "output_text"}:
            parts.append({"type": "text", "text": part.get("text", "")})
        elif part_type in {"input_image", "output_image"}:
            image = {"url": part.get("image_url", "")}
            if "detail" in part:
                image["detail"] = part.get("detail")
            parts.append({"type": "image_url", "image_url": image})
        else:
            parts.append(part)
    return parts


def content_parts_for_responses(content):
    """Normalize content parts to Responses API part types.

    The Responses API uses ``input_text``/``input_image`` part types, while Chat
    Completions uses ``text``/``image_url``. Assistant content replayed from a
    prior turn may arrive as ``output_text``/``output_image``; those map to
    ``input_text``/``input_image`` as well. String content is returned as-is.
    """
    if not isinstance(content, list):
        return content
    parts = []
    for part in content:
        if not isinstance(part, dict):
            parts.append(part)
            continue
        part_type = part.get("type")
        if part_type in {"text", "output_text"}:
            parts.append({"type": "input_text", "text": part.get("text", "")})
        elif part_type in {"image_url", "output_image"}:
            image = part.get("image_url")
            converted = {"type": "input_image"}
            if isinstance(image, dict):
                converted["image_url"] = image.get("url", "")
                if "detail" in image:
                    converted["detail"] = image.get("detail")
            else:
                converted["image_url"] = image or ""
            parts.append(converted)
        else:
            parts.append(part)
    return parts


def _parse_arguments(value):
    """Return a JSON string for tool-call arguments across formats.

    OpenAI/Responses carry arguments as a JSON string; Anthropic carries them as
    a parsed object. The canonical form keeps arguments as a JSON string (OpenAI
    convention), so callers that need an object parse it back.
    """
    if value is None:
        return "{}"
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, separators=(",", ":"))
    except (TypeError, ValueError):
        return "{}"


def _arguments_as_object(value):
    """Return a parsed object for tool-call arguments (Anthropic convention)."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def normalize_tool_calls_from_openai(raw):
    if not isinstance(raw, list):
        return []
    calls = []
    for item in raw:
        if not isinstance(item, dict) or item.get("type") != "function":
            continue
        function = item.get("function") if isinstance(item.get("function"), dict) else {}
        calls.append({
            "id": item.get("id") or "call_" + secrets.token_hex(8),
            "name": function.get("name") or "",
            "arguments": _parse_arguments(function.get("arguments")),
        })
    return calls


def normalize_tool_calls_from_anthropic(content):
    if not isinstance(content, list):
        return []
    calls = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            calls.append({
                "id": block.get("id") or "call_" + secrets.token_hex(8),
                "name": block.get("name") or "",
                "arguments": _parse_arguments(block.get("input")),
            })
    return calls


def normalize_tool_calls_from_responses(output):
    if not isinstance(output, list):
        return []
    calls = []
    for item in output:
        if isinstance(item, dict) and item.get("type") == "function_call":
            calls.append({
                "id": item.get("call_id") or item.get("id") or "call_" + secrets.token_hex(8),
                "name": item.get("name") or "",
                "arguments": _parse_arguments(item.get("arguments")),
            })
    return calls


def normalize_tools_from_openai(raw):
    if not isinstance(raw, list):
        return []
    tools = []
    for item in raw:
        if not isinstance(item, dict) or item.get("type") != "function":
            continue
        function = item.get("function") if isinstance(item.get("function"), dict) else {}
        tool = {"name": function.get("name") or ""}
        if "description" in function:
            tool["description"] = function.get("description")
        if "parameters" in function:
            tool["parameters"] = function.get("parameters")
        tools.append(tool)
    return tools


def normalize_tools_from_anthropic(raw):
    if not isinstance(raw, list):
        return []
    tools = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        tool = {"name": item.get("name") or ""}
        if "description" in item:
            tool["description"] = item.get("description")
        if "input_schema" in item:
            tool["parameters"] = item.get("input_schema")
        tools.append(tool)
    return tools


def normalize_tools_from_responses(raw):
    if not isinstance(raw, list):
        return []
    tools = []
    for item in raw:
        if not isinstance(item, dict) or item.get("type") != "function":
            continue
        tool = {"name": item.get("name") or ""}
        if "description" in item:
            tool["description"] = item.get("description")
        if "parameters" in item:
            tool["parameters"] = item.get("parameters")
        tools.append(tool)
    return tools


def normalize_tool_choice_from_openai(raw):
    if raw == "none":
        return {"mode": "none"}
    if raw == "required":
        return {"mode": "any"}
    if raw == "auto" or raw is None:
        return {"mode": "auto"}
    if isinstance(raw, dict):
        if raw.get("type") == "function":
            function = raw.get("function") if isinstance(raw.get("function"), dict) else {}
            if function.get("name"):
                return {"mode": "tool", "name": function.get("name")}
        if raw.get("type") == "none":
            return {"mode": "none"}
        if raw.get("type") == "required":
            return {"mode": "any"}
    return {"mode": "auto"}


def normalize_tool_choice_from_anthropic(raw):
    if not isinstance(raw, dict):
        return {"mode": "auto"}
    choice_type = raw.get("type")
    if choice_type == "auto":
        return {"mode": "auto"}
    if choice_type == "any":
        return {"mode": "any"}
    if choice_type == "none":
        return {"mode": "none"}
    if choice_type == "tool" and raw.get("name"):
        return {"mode": "tool", "name": raw.get("name")}
    return {"mode": "auto"}


def normalize_tool_choice_from_responses(raw):
    if raw == "none":
        return {"mode": "none"}
    if raw == "required":
        return {"mode": "any"}
    if raw == "auto" or raw is None:
        return {"mode": "auto"}
    if isinstance(raw, dict):
        if raw.get("type") == "function" and raw.get("name"):
            return {"mode": "tool", "name": raw.get("name")}
        if raw.get("type") == "none":
            return {"mode": "none"}
    return {"mode": "auto"}


def tools_for_openai(tools):
    return [{"type": "function", "function": tool} for tool in tools]


def tools_for_anthropic(tools):
    result = []
    for tool in tools:
        converted = {"name": tool.get("name") or ""}
        if "description" in tool:
            converted["description"] = tool.get("description")
        converted["input_schema"] = tool.get("parameters") or {"type": "object", "properties": {}}
        result.append(converted)
    return result


def tools_for_responses(tools):
    result = []
    for tool in tools:
        converted = {"type": "function", "name": tool.get("name") or ""}
        if "description" in tool:
            converted["description"] = tool.get("description")
        if "parameters" in tool:
            converted["parameters"] = tool.get("parameters")
        result.append(converted)
    return result


def tool_choice_for_openai(choice):
    mode = choice.get("mode") if isinstance(choice, dict) else "auto"
    if mode == "none":
        return "none"
    if mode == "any":
        return "required"
    if mode == "tool" and choice.get("name"):
        return {"type": "function", "function": {"name": choice.get("name")}}
    return "auto"


def tool_choice_for_anthropic(choice):
    mode = choice.get("mode") if isinstance(choice, dict) else "auto"
    if mode == "none":
        return {"type": "none"}
    if mode == "any":
        return {"type": "any"}
    if mode == "tool" and choice.get("name"):
        return {"type": "tool", "name": choice.get("name")}
    return {"type": "auto"}


def tool_choice_for_responses(choice):
    mode = choice.get("mode") if isinstance(choice, dict) else "auto"
    if mode == "none":
        return "none"
    if mode == "any":
        return "required"
    if mode == "tool" and choice.get("name"):
        return {"type": "function", "name": choice.get("name")}
    return "auto"


def tool_calls_for_openai(calls):
    return [
        {"id": call.get("id"), "type": "function", "function": {"name": call.get("name"), "arguments": call.get("arguments")}}
        for call in calls
    ]


def tool_calls_for_anthropic(calls):
    return [
        {"type": "tool_use", "id": call.get("id"), "name": call.get("name"), "input": _arguments_as_object(call.get("arguments"))}
        for call in calls
    ]


def tool_calls_for_responses(calls):
    return [
        {"type": "function_call", "call_id": call.get("id"), "name": call.get("name"), "arguments": call.get("arguments")}
        for call in calls
    ]


def text_blocks_from_anthropic(content):
    """Strip tool_use/tool_result blocks, return the remaining text content.

    Used when converting an Anthropic message that mixed text and tool blocks:
    the text parts become the message content, the tool parts become tool_calls.
    """
    if not isinstance(content, list):
        return content
    parts = [block for block in content if isinstance(block, dict) and block.get("type") in {"text", "input_text", "output_text"}]
    if not parts:
        # No text blocks remain (e.g. a pure tool_use assistant message) -> empty string.
        return ""
    return parts


def tool_result_blocks_from_anthropic(content):
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict) and block.get("type") == "tool_result"]


def canonical_from_openai(payload):
    messages = payload.get("messages") if isinstance(payload.get("messages"), list) else []
    system = []
    normal_messages = []
    for message in messages:
        if not isinstance(message, dict):
            continue
        role = message.get("role") or "user"
        content = message.get("content", "")
        if role in {"system", "developer"}:
            text = stringify_content(content)
            if text:
                system.append(text)
            continue
        if role not in {"user", "assistant", "tool"}:
            role = "user"
        entry = {"role": role, "content": content if content is not None else ""}
        if role == "assistant" and message.get("tool_calls"):
            entry["tool_calls"] = normalize_tool_calls_from_openai(message.get("tool_calls"))
        if role == "tool" and message.get("tool_call_id"):
            entry["tool_call_id"] = message.get("tool_call_id")
        normal_messages.append(entry)
    return {
        "model": payload.get("model"),
        "system": system,
        "messages": normal_messages,
        "tools": normalize_tools_from_openai(payload.get("tools")),
        "tool_choice": normalize_tool_choice_from_openai(payload.get("tool_choice")),
        "params": dict(payload),
    }


def canonical_from_anthropic(payload):
    system = []
    raw_system = payload.get("system")
    if isinstance(raw_system, list):
        text = stringify_content(raw_system)
        if text:
            system.append(text)
    elif raw_system:
        system.append(str(raw_system))
    messages = []
    for message in (payload.get("messages") if isinstance(payload.get("messages"), list) else []):
        if not isinstance(message, dict):
            continue
        role = message.get("role") if message.get("role") in {"user", "assistant"} else "user"
        content = message.get("content", "")
        if role == "assistant":
            tool_calls = normalize_tool_calls_from_anthropic(content)
            text_content = text_blocks_from_anthropic(content)
            entry = {"role": "assistant", "content": text_content if text_content else ""}
            if tool_calls:
                entry["tool_calls"] = tool_calls
            messages.append(entry)
        elif role == "user":
            tool_results = tool_result_blocks_from_anthropic(content)
            if tool_results:
                # Each tool_result block becomes its own canonical tool message so
                # downstream formats can emit per-call results (OpenAI tool role /
                # Responses function_call_output).
                for block in tool_results:
                    result_content = block.get("content", "")
                    if isinstance(result_content, list):
                        result_content = stringify_content(result_content)
                    elif not isinstance(result_content, str):
                        result_content = stringify_content(result_content)
                    messages.append({
                        "role": "tool",
                        "content": result_content,
                        "tool_call_id": block.get("tool_use_id") or "",
                    })
                # If the user message mixed text and tool_result, also carry the text.
                text_content = text_blocks_from_anthropic(content)
                if text_content:
                    messages.append({"role": "user", "content": text_content})
            else:
                messages.append({"role": "user", "content": content})
        else:
            messages.append({"role": role, "content": content})
    return {
        "model": payload.get("model"),
        "system": system,
        "messages": messages,
        "tools": normalize_tools_from_anthropic(payload.get("tools")),
        "tool_choice": normalize_tool_choice_from_anthropic(payload.get("tool_choice")),
        "params": dict(payload),
    }


def canonical_from_responses(payload):
    system = []
    instructions = payload.get("instructions")
    if instructions:
        system.append(str(instructions))
    messages = []
    input_value = payload.get("input")
    if isinstance(input_value, str):
        messages.append({"role": "user", "content": input_value})
    elif isinstance(input_value, dict):
        messages.append({
            "role": input_value.get("role") or "user",
            "content": input_value.get("content", ""),
        })
    elif isinstance(input_value, list):
        for item in input_value:
            if isinstance(item, str):
                messages.append({"role": "user", "content": item})
            elif isinstance(item, dict):
                item_type = item.get("type")
                if item_type == "function_call":
                    messages.append({
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [{
                            "id": item.get("call_id") or item.get("id") or "call_" + secrets.token_hex(8),
                            "name": item.get("name") or "",
                            "arguments": _parse_arguments(item.get("arguments")),
                        }],
                    })
                elif item_type == "function_call_output":
                    output = item.get("output", "")
                    if not isinstance(output, str):
                        output = stringify_content(output)
                    messages.append({
                        "role": "tool",
                        "content": output,
                        "tool_call_id": item.get("call_id") or "",
                    })
                else:
                    role = item.get("role") or "user"
                    if role not in {"user", "assistant", "system", "developer", "tool"}:
                        role = "user"
                    content = item.get("content", item.get("text", ""))
                    if role in {"system", "developer"}:
                        text = stringify_content(content)
                        if text:
                            system.append(text)
                    else:
                        messages.append({"role": role, "content": content})
    return {
        "model": payload.get("model"),
        "system": system,
        "messages": messages,
        "tools": normalize_tools_from_responses(payload.get("tools")),
        "tool_choice": normalize_tool_choice_from_responses(payload.get("tool_choice")),
        "params": dict(payload),
    }


def canonical_request(payload, source_format):
    if source_format == "anthropic":
        return canonical_from_anthropic(payload)
    if source_format == "responses":
        return canonical_from_responses(payload)
    return canonical_from_openai(payload)


def copy_common_request_params(params, target, names):
    for name in names:
        if name in params and params.get(name) is not None:
            target[name] = params.get(name)


def request_to_openai(canonical):
    params = canonical.get("params") or {}
    payload = {"model": canonical.get("model"), "messages": []}
    for system_message in canonical.get("system") or []:
        payload["messages"].append({"role": "system", "content": system_message})
    for message in canonical.get("messages") or []:
        role = message.get("role") if message.get("role") in {"user", "assistant", "tool"} else "user"
        content = content_parts_for_openai(message.get("content", ""))
        # OpenAI Chat Completions requires content=null (not "") on assistant
        # messages that carry tool_calls; empty-string content is rejected 400
        # by DeepSeek/Kimi and other strict providers.
        if role == "assistant" and message.get("tool_calls") and not content:
            content = None
        entry = {"role": role, "content": content}
        if role == "assistant" and message.get("tool_calls"):
            entry["tool_calls"] = tool_calls_for_openai(message.get("tool_calls"))
        if role == "tool" and message.get("tool_call_id"):
            entry["tool_call_id"] = message.get("tool_call_id")
        payload["messages"].append(entry)
    copy_common_request_params(params, payload, ("temperature", "top_p", "stop", "presence_penalty", "frequency_penalty", "n"))
    if "max_tokens" in params:
        payload["max_tokens"] = params.get("max_tokens")
    elif "max_completion_tokens" in params:
        payload["max_tokens"] = params.get("max_completion_tokens")
    elif "max_output_tokens" in params:
        payload["max_tokens"] = params.get("max_output_tokens")
    if canonical.get("tools"):
        payload["tools"] = tools_for_openai(canonical.get("tools"))
    if canonical.get("tools") and canonical.get("tool_choice"):
        payload["tool_choice"] = tool_choice_for_openai(canonical.get("tool_choice"))
    payload["stream"] = False
    return payload


def request_to_anthropic(canonical):
    params = canonical.get("params") or {}
    payload = {"model": canonical.get("model"), "messages": []}
    system_text = "\n\n".join(item for item in (canonical.get("system") or []) if item)
    if system_text:
        payload["system"] = system_text
    for message in canonical.get("messages") or []:
        role = message.get("role")
        if role == "assistant":
            content = message.get("content", "")
            if message.get("tool_calls"):
                # Anthropic expects tool_use blocks inside the same assistant
                # content array as any text blocks.
                blocks = list(content) if isinstance(content, list) else []
                if isinstance(content, str) and content:
                    blocks = [{"type": "text", "text": content}]
                blocks.extend(tool_calls_for_anthropic(message.get("tool_calls")))
                content = blocks
            payload["messages"].append({"role": "assistant", "content": content})
        elif role == "tool":
            # Anthropic has no tool role; tool results go in a user message as
            # tool_result content blocks keyed by the originating tool_use id.
            tool_call_id = message.get("tool_call_id") or ""
            result_content = message.get("content", "")
            if not isinstance(result_content, str):
                result_content = stringify_content(result_content)
            payload["messages"].append({
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": tool_call_id, "content": result_content}],
            })
        else:
            role = "user" if role not in {"user", "assistant"} else role
            payload["messages"].append({"role": role, "content": message.get("content", "")})
    if "max_tokens" in params:
        payload["max_tokens"] = params.get("max_tokens")
    elif "max_completion_tokens" in params:
        payload["max_tokens"] = params.get("max_completion_tokens")
    elif "max_output_tokens" in params:
        payload["max_tokens"] = params.get("max_output_tokens")
    else:
        payload["max_tokens"] = 4096
    copy_common_request_params(params, payload, ("temperature", "top_p", "stop_sequences"))
    if "stop" in params and "stop_sequences" not in payload:
        stop = params.get("stop")
        payload["stop_sequences"] = stop if isinstance(stop, list) else [stop]
    if canonical.get("tools"):
        payload["tools"] = tools_for_anthropic(canonical.get("tools"))
    if canonical.get("tools") and canonical.get("tool_choice"):
        payload["tool_choice"] = tool_choice_for_anthropic(canonical.get("tool_choice"))
    payload["stream"] = False
    return payload


def request_to_responses(canonical):
    params = canonical.get("params") or {}
    payload = {"model": canonical.get("model")}
    system_text = "\n\n".join(item for item in (canonical.get("system") or []) if item)
    if system_text:
        payload["instructions"] = system_text
    input_items = []
    for message in canonical.get("messages") or []:
        role = message.get("role")
        if role == "assistant" and message.get("tool_calls"):
            # Each tool call becomes its own function_call input item.
            for call in tool_calls_for_responses(message.get("tool_calls")):
                input_items.append(call)
        elif role == "tool" and message.get("tool_call_id"):
            input_items.append({
                "type": "function_call_output",
                "call_id": message.get("tool_call_id") or "",
                "output": message.get("content", "") if isinstance(message.get("content", ""), str) else stringify_content(message.get("content", "")),
            })
        else:
            role = "user" if role not in {"user", "assistant"} else role
            input_items.append({"role": role, "content": content_parts_for_responses(message.get("content", ""))})
    payload["input"] = input_items
    copy_common_request_params(params, payload, ("temperature", "top_p"))
    if "max_output_tokens" in params:
        payload["max_output_tokens"] = params.get("max_output_tokens")
    elif "max_tokens" in params:
        payload["max_output_tokens"] = params.get("max_tokens")
    elif "max_completion_tokens" in params:
        payload["max_output_tokens"] = params.get("max_completion_tokens")
    if canonical.get("tools"):
        payload["tools"] = tools_for_responses(canonical.get("tools"))
    if canonical.get("tools") and canonical.get("tool_choice"):
        payload["tool_choice"] = tool_choice_for_responses(canonical.get("tool_choice"))
    payload["stream"] = False
    return payload


def convert_request_payload(payload, source_format, target_format):
    if source_format == target_format or not isinstance(payload, dict):
        return payload
    canonical = canonical_request(payload, source_format)
    if target_format == "anthropic":
        return request_to_anthropic(canonical)
    if target_format == "responses":
        return request_to_responses(canonical)
    return request_to_openai(canonical)


def normalize_openai_usage(usage):
    usage = usage if isinstance(usage, dict) else {}
    input_tokens = usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0
    output_tokens = usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0
    total_tokens = usage.get("total_tokens", input_tokens + output_tokens) or 0
    return {"prompt_tokens": input_tokens, "completion_tokens": output_tokens, "total_tokens": total_tokens}


def normalize_anthropic_usage(usage):
    usage = usage if isinstance(usage, dict) else {}
    input_tokens = usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0
    output_tokens = usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0
    result = {"input_tokens": input_tokens, "output_tokens": output_tokens}
    for name in ("cache_creation_input_tokens", "cache_read_input_tokens"):
        if name in usage:
            result[name] = usage.get(name) or 0
    return result


def normalize_responses_usage(usage):
    usage = usage if isinstance(usage, dict) else {}
    input_tokens = usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0
    output_tokens = usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0
    total_tokens = usage.get("total_tokens", input_tokens + output_tokens) or 0
    return {"input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": total_tokens}


def response_text_from_openai(payload):
    choices = payload.get("choices") if isinstance(payload.get("choices"), list) else []
    if not choices or not isinstance(choices[0], dict):
        return ""
    message = choices[0].get("message") if isinstance(choices[0].get("message"), dict) else {}
    return stringify_content(message.get("content", ""))


def response_text_from_anthropic(payload):
    content = payload.get("content", "")
    if isinstance(content, list):
        # Keep only text blocks; tool_use blocks are handled as tool_calls.
        text_blocks = [block for block in content if isinstance(block, dict) and block.get("type") == "text"]
        return stringify_content(text_blocks)
    return stringify_content(content)


def response_text_from_responses(payload):
    if isinstance(payload.get("output_text"), str):
        return payload.get("output_text")
    texts = []
    for output in (payload.get("output") if isinstance(payload.get("output"), list) else []):
        if not isinstance(output, dict):
            continue
        # function_call output items carry no text; they are handled as tool_calls.
        if output.get("type") == "function_call":
            continue
        content = output.get("content")
        text = stringify_content(content)
        if text:
            texts.append(text)
    return "\n".join(texts)


def canonical_response(payload, source_format):
    if source_format == "anthropic":
        text = response_text_from_anthropic(payload)
        tool_calls = normalize_tool_calls_from_anthropic(payload.get("content", ""))
        usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
        stop_reason = payload.get("stop_reason") or ("tool_calls" if tool_calls else "stop")
        return {
            "id": payload.get("id") or "msg_" + secrets.token_hex(12),
            "model": payload.get("model"),
            "text": text,
            "tool_calls": tool_calls,
            "usage": usage,
            "stop_reason": stop_reason,
        }
    if source_format == "responses":
        text = response_text_from_responses(payload)
        tool_calls = normalize_tool_calls_from_responses(payload.get("output"))
        usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
        status = payload.get("status")
        if status == "incomplete":
            stop_reason = "max_tokens"
        elif tool_calls:
            stop_reason = "tool_calls"
        else:
            stop_reason = "stop"
        return {
            "id": payload.get("id") or "resp_" + secrets.token_hex(12),
            "model": payload.get("model"),
            "text": text,
            "tool_calls": tool_calls,
            "usage": usage,
            "stop_reason": stop_reason,
        }
    choices = payload.get("choices") if isinstance(payload.get("choices"), list) else []
    message = choices[0].get("message") if choices and isinstance(choices[0], dict) else {}
    finish_reason = choices[0].get("finish_reason") if choices and isinstance(choices[0], dict) else "stop"
    tool_calls = normalize_tool_calls_from_openai(message.get("tool_calls"))
    return {
        "id": payload.get("id") or "chatcmpl-" + secrets.token_hex(12),
        "model": payload.get("model"),
        "text": response_text_from_openai(payload),
        "tool_calls": tool_calls,
        "usage": payload.get("usage") if isinstance(payload.get("usage"), dict) else {},
        "stop_reason": finish_reason or ("tool_calls" if tool_calls else "stop"),
    }


def openai_stop_reason(reason):
    if reason in {"end_turn", "stop_sequence"}:
        return "stop"
    if reason == "max_tokens":
        return "length"
    if reason == "tool_use":
        return "tool_calls"
    return reason or "stop"


def anthropic_stop_reason(reason):
    if reason == "stop":
        return "end_turn"
    if reason == "length":
        return "max_tokens"
    if reason == "tool_calls":
        return "tool_use"
    return reason or "end_turn"


def response_to_openai(canonical):
    tool_calls = canonical.get("tool_calls") or []
    message = {"role": "assistant", "content": canonical.get("text") or ""}
    if tool_calls:
        message["tool_calls"] = tool_calls_for_openai(tool_calls)
        # OpenAI expects null content when the assistant only called tools.
        if not message["content"]:
            message["content"] = None
    return {
        "id": "chatcmpl-" + secrets.token_hex(12),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": canonical.get("model") or "",
        "choices": [{
            "index": 0,
            "message": message,
            "finish_reason": openai_stop_reason(canonical.get("stop_reason")),
        }],
        "usage": normalize_openai_usage(canonical.get("usage")),
    }


def response_to_anthropic(canonical):
    tool_calls = canonical.get("tool_calls") or []
    content = []
    if canonical.get("text"):
        content.append({"type": "text", "text": canonical.get("text")})
    if tool_calls:
        content.extend(tool_calls_for_anthropic(tool_calls))
    if not content:
        content.append({"type": "text", "text": ""})
    return {
        "id": "msg_" + secrets.token_hex(12),
        "type": "message",
        "role": "assistant",
        "model": canonical.get("model") or "",
        "content": content,
        "stop_reason": anthropic_stop_reason(canonical.get("stop_reason")),
        "stop_sequence": None,
        "usage": normalize_anthropic_usage(canonical.get("usage")),
    }


def response_to_responses(canonical):
    text = canonical.get("text") or ""
    tool_calls = canonical.get("tool_calls") or []
    stop_reason = canonical.get("stop_reason")
    status = "incomplete" if stop_reason == "max_tokens" else "completed"
    output = []
    if text:
        output.append({
            "id": "msg_" + secrets.token_hex(12),
            "type": "message",
            "status": status,
            "role": "assistant",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        })
    for call in tool_calls:
        output.append({
            "id": "fc_" + secrets.token_hex(12),
            "type": "function_call",
            "status": status,
            "call_id": call.get("id"),
            "name": call.get("name"),
            "arguments": call.get("arguments"),
        })
    if not output:
        output.append({
            "id": "msg_" + secrets.token_hex(12),
            "type": "message",
            "status": status,
            "role": "assistant",
            "content": [{"type": "output_text", "text": "", "annotations": []}],
        })
    return {
        "id": "resp_" + secrets.token_hex(12),
        "object": "response",
        "created_at": int(time.time()),
        "status": status,
        "model": canonical.get("model") or "",
        "output": output,
        "output_text": text,
        "usage": normalize_responses_usage(canonical.get("usage")),
    }


def convert_response_payload(payload, source_format, target_format):
    if source_format == target_format or not isinstance(payload, dict):
        return payload
    canonical = canonical_response(payload, source_format)
    if target_format == "anthropic":
        return response_to_anthropic(canonical)
    if target_format == "responses":
        return response_to_responses(canonical)
    return response_to_openai(canonical)


def _responses_sse(event_type, data):
    """Format one Responses API SSE event with an event: line + data: line."""
    return ("event: " + event_type + "\ndata: " + json.dumps(data, ensure_ascii=False) + "\n\n").encode("utf-8")


def _anthropic_sse(event_type, data):
    return ("event: " + event_type + "\ndata: " + json.dumps(data, ensure_ascii=False) + "\n\n").encode("utf-8")


def _openai_chat_sse(data):
    return ("data: " + json.dumps(data, ensure_ascii=False) + "\n\n").encode("utf-8")


class _StreamClientDisconnected(Exception):
    """Raised when the client disconnects mid-stream; used to stop writing cleanly."""


def openai_reasoning_delta(delta):
    if not isinstance(delta, dict):
        return ""
    for name in ("reasoning_content", "reasoning", "thinking"):
        value = delta.get(name)
        if isinstance(value, str) and value:
            return value
    return ""


def openai_reasoning_signature_delta(delta):
    if not isinstance(delta, dict):
        return ""
    for name in ("reasoning_signature", "thinking_signature", "signature"):
        value = delta.get(name)
        if isinstance(value, str) and value:
            return value
    return ""


def stream_chat_to_responses_sse(handler, stdout, status, resp_id, model):
    """Convert a streaming Chat Completions SSE response to Responses API SSE.

    Reads Chat Completions chunks from ``stdout`` (a curl subprocess pipe) and
    writes Responses API SSE events to ``handler.wfile`` in real time. This is
    the streaming counterpart of response_to_responses: the same lifecycle
    events codex's SDK expects (response.created → output_item.added →
    output_text.delta → output_item.done → response.completed).

    Adapted from the event-sequence approach in erubescent/codex-zai-proxy,
    but synchronous and integrated with the relay's curl transport.
    """
    created = int(time.time())
    output_index = 0
    msg_id = "msg_" + secrets.token_hex(12)
    text_started = False
    full_text = ""
    tool_calls_map = {}
    usage_info = {}
    buffer = b""

    def write(event_type, data):
        try:
            handler.wfile.write(_responses_sse(event_type, data))
            handler.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            raise _StreamClientDisconnected()

    # Phase 0: response.created + response.in_progress
    empty_response = {
        "id": resp_id,
        "object": "response",
        "created_at": created,
        "status": "in_progress",
        "model": model,
        "output": [],
        "usage": None,
    }
    write("response.created", {"type": "response.created", "response": empty_response})
    write("response.in_progress", {"type": "response.in_progress", "response": empty_response})

    # If the upstream returned an error status, emit response.failed and stop.
    if status >= 400:
        write("response.failed", {
            "type": "response.failed",
            "response": {
                "id": resp_id,
                "object": "response",
                "created_at": created,
                "status": "failed",
                "model": model,
                "output": [],
                "error": {"code": "server_error", "message": "upstream returned status %d" % status},
            },
        })
        handler.wfile.write(b"data: [DONE]\n\n")
        handler.wfile.flush()
        return

    def close_text_item():
        nonlocal text_started, output_index
        if not text_started:
            return
        write("response.output_item.done", {
            "type": "response.output_item.done",
            "output_index": output_index,
            "item": {
                "id": msg_id,
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": full_text, "annotations": []}],
            },
        })
        output_index += 1
        text_started = False

    # Read the SSE stream incrementally from curl's stdout.
    done = False
    while not done:
        chunk = stdout.read1(64 * 1024)
        if not chunk:
            break
        buffer += chunk
        # Process complete lines (SSE events are separated by \n\n, lines by \n).
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data_str = line[5:].strip().decode("utf-8", errors="replace")
            if data_str == "[DONE]":
                done = True  # upstream finished; stop reading
                break
            try:
                parsed = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if parsed.get("usage"):
                usage_info = parsed.get("usage")
            choices = parsed.get("choices") if isinstance(parsed.get("choices"), list) else []
            if not choices:
                continue
            delta = choices[0].get("delta") if isinstance(choices[0], dict) else {}
            finish_reason = choices[0].get("finish_reason") if isinstance(choices[0], dict) else None

            # Text content delta
            content = delta.get("content") if isinstance(delta, dict) else None
            if content:
                if not text_started:
                    write("response.output_item.added", {
                        "type": "response.output_item.added",
                        "output_index": output_index,
                        "item": {"id": msg_id, "type": "message", "role": "assistant", "status": "in_progress", "content": []},
                    })
                    text_started = True
                full_text += content
                write("response.output_text.delta", {
                    "type": "response.output_text.delta",
                    "item_id": msg_id,
                    "output_index": output_index,
                    "content_index": 0,
                    "delta": content,
                })

            # Tool call deltas (split across chunks, tracked by index)
            tool_calls = delta.get("tool_calls") if isinstance(delta, dict) else None
            if isinstance(tool_calls, list):
                for tc in tool_calls:
                    if not isinstance(tc, dict):
                        continue
                    tc_index = tc.get("index", 0)
                    if tc_index not in tool_calls_map:
                        # First chunk for this tool call: close any open text item, then open function_call.
                        close_text_item()
                        tc_id = tc.get("id") or "call_" + secrets.token_hex(8)
                        fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
                        tool_calls_map[tc_index] = {
                            "call_id": tc_id,
                            "name": fn.get("name", ""),
                            "arguments": fn.get("arguments", ""),
                            "output_index": output_index,
                        }
                        write("response.output_item.added", {
                            "type": "response.output_item.added",
                            "output_index": output_index,
                            "item": {
                                "id": tc_id,
                                "type": "function_call",
                                "call_id": tc_id,
                                "name": fn.get("name", ""),
                                "arguments": "",
                                "status": "in_progress",
                            },
                        })
                        output_index += 1
                    else:
                        fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
                        if fn.get("arguments"):
                            tool_calls_map[tc_index]["arguments"] += fn.get("arguments", "")
                            write("response.function_call_arguments.delta", {
                                "type": "response.function_call_arguments.delta",
                                "item_id": tool_calls_map[tc_index]["call_id"],
                                "output_index": tool_calls_map[tc_index]["output_index"],
                                "delta": fn.get("arguments", ""),
                            })

            # Finish: close all open items.
            if finish_reason:
                close_text_item()
                for idx in sorted(tool_calls_map.keys()):
                    tc = tool_calls_map[idx]
                    write("response.function_call_arguments.done", {
                        "type": "response.function_call_arguments.done",
                        "item_id": tc["call_id"],
                        "output_index": tc["output_index"],
                        "arguments": tc["arguments"],
                    })
                    write("response.output_item.done", {
                        "type": "response.output_item.done",
                        "output_index": tc["output_index"],
                        "item": {
                            "id": tc["call_id"],
                            "type": "function_call",
                            "call_id": tc["call_id"],
                            "name": tc["name"],
                            "arguments": tc["arguments"],
                            "status": "completed",
                        },
                    })
                tool_calls_map.clear()

    # Stream ended: close any still-open items (some models omit finish_reason).
    close_text_item()
    for idx in sorted(tool_calls_map.keys()):
        tc = tool_calls_map[idx]
        write("response.function_call_arguments.done", {
            "type": "response.function_call_arguments.done",
            "item_id": tc["call_id"],
            "output_index": tc["output_index"],
            "arguments": tc["arguments"],
        })
        write("response.output_item.done", {
            "type": "response.output_item.done",
            "output_index": tc["output_index"],
            "item": {
                "id": tc["call_id"],
                "type": "function_call",
                "call_id": tc["call_id"],
                "name": tc["name"],
                "arguments": tc["arguments"],
                "status": "completed",
            },
        })

    # Build the final output array for response.completed.
    output_items = []
    if full_text:
        output_items.append({
            "id": msg_id,
            "type": "message",
            "role": "assistant",
            "status": "completed",
            "content": [{"type": "output_text", "text": full_text, "annotations": []}],
        })
    for idx in sorted(tool_calls_map.keys()):
        tc = tool_calls_map[idx]
        output_items.append({
            "id": tc["call_id"],
            "type": "function_call",
            "call_id": tc["call_id"],
            "name": tc["name"],
            "arguments": tc["arguments"],
            "status": "completed",
        })

    usage = normalize_responses_usage(usage_info)
    write("response.completed", {
        "type": "response.completed",
        "response": {
            "id": resp_id,
            "object": "response",
            "created_at": created,
            "status": "completed",
            "model": model,
            "output": output_items,
            "usage": usage,
        },
    })
    handler.wfile.write(b"data: [DONE]\n\n")
    handler.wfile.flush()


def stream_chat_to_anthropic_sse(handler, stdout, status, msg_id, model):
    """Convert OpenAI Chat Completions SSE into Anthropic Messages SSE."""
    buffer = b""
    content_index = 0
    thinking_open = False
    text_open = False
    tool_blocks = {}
    usage_info = {}
    stop_reason = None

    def write(event_type, data):
        try:
            handler.wfile.write(_anthropic_sse(event_type, data))
            handler.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            raise _StreamClientDisconnected()

    def close_thinking_block():
        nonlocal thinking_open, content_index
        if not thinking_open:
            return
        write("content_block_stop", {"type": "content_block_stop", "index": content_index})
        content_index += 1
        thinking_open = False

    def close_text_block():
        nonlocal text_open, content_index
        if not text_open:
            return
        write("content_block_stop", {"type": "content_block_stop", "index": content_index})
        content_index += 1
        text_open = False

    def close_tool_blocks():
        nonlocal content_index
        for tool_index in sorted(tool_blocks.keys()):
            block = tool_blocks[tool_index]
            if block.get("open"):
                write("content_block_stop", {"type": "content_block_stop", "index": block["content_index"]})
                block["open"] = False
        content_index = max([content_index] + [block["content_index"] + 1 for block in tool_blocks.values()])

    write("message_start", {
        "type": "message_start",
        "message": {
            "id": msg_id,
            "type": "message",
            "role": "assistant",
            "model": model or "",
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {"input_tokens": 0, "output_tokens": 0},
        },
    })

    if status >= 400:
        write("message_delta", {
            "type": "message_delta",
            "delta": {"stop_reason": "end_turn", "stop_sequence": None},
            "usage": {"output_tokens": 0},
        })
        write("message_stop", {"type": "message_stop"})
        return

    done = False
    while not done:
        chunk = stdout.read1(64 * 1024)
        if not chunk:
            break
        buffer += chunk
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data_str = line[5:].strip().decode("utf-8", errors="replace")
            if data_str == "[DONE]":
                done = True
                break
            try:
                parsed = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if parsed.get("model"):
                model = parsed.get("model") or model
            if isinstance(parsed.get("usage"), dict):
                usage_info.update(parsed.get("usage"))
            choices = parsed.get("choices") if isinstance(parsed.get("choices"), list) else []
            if not choices or not isinstance(choices[0], dict):
                continue
            choice = choices[0]
            delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
            if choice.get("finish_reason"):
                stop_reason = choice.get("finish_reason")

            reasoning = openai_reasoning_delta(delta)
            if reasoning:
                close_text_block()
                close_tool_blocks()
                if not thinking_open:
                    write("content_block_start", {
                        "type": "content_block_start",
                        "index": content_index,
                        "content_block": {"type": "thinking", "thinking": ""},
                    })
                    thinking_open = True
                write("content_block_delta", {
                    "type": "content_block_delta",
                    "index": content_index,
                    "delta": {"type": "thinking_delta", "thinking": reasoning},
                })
            signature = openai_reasoning_signature_delta(delta)
            if signature and thinking_open:
                write("content_block_delta", {
                    "type": "content_block_delta",
                    "index": content_index,
                    "delta": {"type": "signature_delta", "signature": signature},
                })

            content = delta.get("content")
            if content:
                if not text_open:
                    close_thinking_block()
                    close_tool_blocks()
                    write("content_block_start", {
                        "type": "content_block_start",
                        "index": content_index,
                        "content_block": {"type": "text", "text": ""},
                    })
                    text_open = True
                write("content_block_delta", {
                    "type": "content_block_delta",
                    "index": content_index,
                    "delta": {"type": "text_delta", "text": content},
                })

            tool_calls = delta.get("tool_calls")
            if isinstance(tool_calls, list):
                close_thinking_block()
                close_text_block()
                for tool_call in tool_calls:
                    if not isinstance(tool_call, dict):
                        continue
                    tool_index = tool_call.get("index", 0)
                    function = tool_call.get("function") if isinstance(tool_call.get("function"), dict) else {}
                    if tool_index not in tool_blocks:
                        tool_blocks[tool_index] = {
                            "content_index": content_index,
                            "id": tool_call.get("id") or "call_" + secrets.token_hex(8),
                            "name": function.get("name") or "",
                            "open": True,
                        }
                        write("content_block_start", {
                            "type": "content_block_start",
                            "index": content_index,
                            "content_block": {
                                "type": "tool_use",
                                "id": tool_blocks[tool_index]["id"],
                                "name": tool_blocks[tool_index]["name"],
                                "input": {},
                            },
                        })
                        content_index += 1
                    elif function.get("name") and not tool_blocks[tool_index].get("name"):
                        tool_blocks[tool_index]["name"] = function.get("name")
                    arguments = function.get("arguments")
                    if arguments:
                        write("content_block_delta", {
                            "type": "content_block_delta",
                            "index": tool_blocks[tool_index]["content_index"],
                            "delta": {"type": "input_json_delta", "partial_json": arguments},
                        })

    close_thinking_block()
    close_text_block()
    close_tool_blocks()
    usage = normalize_anthropic_usage(usage_info)
    write("message_delta", {
        "type": "message_delta",
        "delta": {"stop_reason": anthropic_stop_reason(stop_reason), "stop_sequence": None},
        "usage": {"output_tokens": usage.get("output_tokens", 0)},
    })
    write("message_stop", {"type": "message_stop"})


def stream_anthropic_to_openai_sse(handler, stdout, status, chat_id, model):
    """Convert Anthropic Messages SSE into OpenAI Chat Completions SSE."""
    created = int(time.time())
    buffer = b""
    block_to_tool_index = {}
    thinking_blocks = set()
    tool_call_count = 0
    usage_info = {}
    stop_reason = None

    def write_chunk(delta, finish_reason=None, usage=None):
        payload = {
            "id": chat_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model or "",
            "choices": [{
                "index": 0,
                "delta": delta,
                "finish_reason": finish_reason,
            }],
        }
        if usage is not None:
            payload["usage"] = usage
        try:
            handler.wfile.write(_openai_chat_sse(payload))
            handler.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            raise _StreamClientDisconnected()

    if status >= 400:
        write_chunk({"role": "assistant"}, finish_reason="stop")
        handler.wfile.write(b"data: [DONE]\n\n")
        handler.wfile.flush()
        return

    write_chunk({"role": "assistant"})

    done = False
    while not done:
        chunk = stdout.read1(64 * 1024)
        if not chunk:
            break
        buffer += chunk
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data_str = line[5:].strip().decode("utf-8", errors="replace")
            if data_str == "[DONE]":
                done = True
                break
            try:
                parsed = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            event_type = parsed.get("type")
            if event_type == "message_start":
                message = parsed.get("message") if isinstance(parsed.get("message"), dict) else {}
                model = message.get("model") or model
                if isinstance(message.get("usage"), dict):
                    usage_info.update(message.get("usage"))
            elif event_type == "content_block_start":
                block_index = parsed.get("index")
                block = parsed.get("content_block") if isinstance(parsed.get("content_block"), dict) else {}
                if block.get("type") == "tool_use":
                    tool_index = tool_call_count
                    tool_call_count += 1
                    block_to_tool_index[block_index] = tool_index
                    write_chunk({
                        "tool_calls": [{
                            "index": tool_index,
                            "id": block.get("id") or "call_" + secrets.token_hex(8),
                            "type": "function",
                            "function": {
                                "name": block.get("name") or "",
                                "arguments": "",
                            },
                        }],
                    })
                elif block.get("type") == "thinking":
                    thinking_blocks.add(block_index)
            elif event_type == "content_block_delta":
                block_index = parsed.get("index")
                delta = parsed.get("delta") if isinstance(parsed.get("delta"), dict) else {}
                if delta.get("type") == "text_delta":
                    text = delta.get("text") or ""
                    if text:
                        write_chunk({"content": text})
                elif delta.get("type") == "thinking_delta":
                    thinking = delta.get("thinking") or ""
                    if thinking:
                        thinking_blocks.add(block_index)
                        write_chunk({"reasoning_content": thinking})
                elif delta.get("type") == "signature_delta":
                    signature = delta.get("signature") or ""
                    if signature and block_index in thinking_blocks:
                        write_chunk({"reasoning_signature": signature})
                elif delta.get("type") == "input_json_delta":
                    partial = delta.get("partial_json") or ""
                    if partial and block_index in block_to_tool_index:
                        write_chunk({
                            "tool_calls": [{
                                "index": block_to_tool_index[block_index],
                                "function": {"arguments": partial},
                            }],
                        })
            elif event_type == "message_delta":
                delta = parsed.get("delta") if isinstance(parsed.get("delta"), dict) else {}
                stop_reason = delta.get("stop_reason") or stop_reason
                if isinstance(parsed.get("usage"), dict):
                    usage_info.update(parsed.get("usage"))
            elif event_type == "message_stop":
                done = True
                break

    usage = normalize_openai_usage(usage_info) if usage_info else None
    write_chunk({}, finish_reason=openai_stop_reason(stop_reason), usage=usage)
    handler.wfile.write(b"data: [DONE]\n\n")
    handler.wfile.flush()


def maybe_convert_response_body(response_body, content_type, status, upstream_format, incoming_format):
    if upstream_format == incoming_format or status >= 400:
        return response_body, content_type
    if "json" not in (content_type or "").lower():
        return response_body, content_type
    try:
        payload = json.loads(response_body.decode("utf-8"))
    except Exception:
        return response_body, content_type
    converted = convert_response_payload(payload, upstream_format, incoming_format)
    return json_bytes(converted), "application/json"


def parse_curl_response(raw):
    normalized = raw.replace(b"\r\n", b"\n")
    position = 0
    header_blob = b""
    while normalized[position:].startswith(b"HTTP/"):
        header_end = normalized.find(b"\n\n", position)
        if header_end < 0:
            return 502, {}, raw
        header_blob = normalized[position:header_end]
        position = header_end + 2
    body = normalized[position:]
    lines = header_blob.decode("iso-8859-1", errors="replace").split("\n")
    status = 502
    headers = {}
    if lines and lines[0].startswith("HTTP/"):
        parts = lines[0].split()
        if len(parts) >= 2 and parts[1].isdigit():
            status = int(parts[1])
    for line in lines[1:]:
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        headers[name.strip()] = value.strip()
    return status, headers, body


def parse_curl_header_block(header_blob):
    lines = header_blob.replace(b"\r\n", b"\n").decode("iso-8859-1", errors="replace").split("\n")
    status = 502
    headers = {}
    if lines and lines[0].startswith("HTTP/"):
        parts = lines[0].split()
        if len(parts) >= 2 and parts[1].isdigit():
            status = int(parts[1])
    for line in lines[1:]:
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        headers[name.strip()] = value.strip()
    return status, headers


class ApiRelayHandler(BaseHTTPRequestHandler):
    server_version = "api-relay/2.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - - [%s] %s\n" % (
            self.address_string(),
            self.log_date_time_string(),
            fmt % args,
        ))

    @property
    def config(self):
        return load_config(self.server.config_path)

    def send_json(self, status, payload):
        body = json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.add_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, status, html):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def add_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-API-Key, Anthropic-Version, Anthropic-Beta")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def do_OPTIONS(self):
        self.send_response(204)
        self.add_cors_headers()
        self.end_headers()

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path in {"/admin", "/admin/"}:
            if not self.is_admin_authorized():
                return
            self.send_html(200, ADMIN_HTML)
            return
        if path == "/admin/config":
            if not self.is_admin_authorized():
                return
            self.send_json(200, self.config)
            return
        if path in {"/health", "/v1/health"}:
            self.send_json(200, {"ok": True})
            return
        if path == "/v1/models":
            api_key = self.authorize_api_key()
            if not api_key:
                return
            config = self.config
            model_ids = sorted(
                name for name, model in config["models"].items()
                if model.get("enabled", True)
            )
            self.send_json(200, {"object": "list", "data": [public_model_entry(model_id) for model_id in model_ids]})
            return
        self.proxy_request()

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/admin/config":
            if not self.is_admin_authorized():
                return
            try:
                config = json.loads(self.read_body().decode("utf-8"))
                self.send_json(200, write_config(self.server.config_path, config))
            except Exception as error:
                self.send_json(400, {"error": str(error)})
            return
        if path == "/admin/api-keys":
            if not self.is_admin_authorized():
                return
            payload = self.read_json_body(default={})
            config = self.config
            key = "sk-relay_" + secrets.token_hex(24)
            config["api_keys"][key] = normalize_api_key_record((payload.get("name") or "unnamed").strip())
            self.send_json(200, write_config(self.server.config_path, config))
            return
        if path == "/admin/api-keys/delete":
            if not self.is_admin_authorized():
                return
            payload = self.read_json_body(default={})
            config = self.config
            config["api_keys"].pop(payload.get("key", ""), None)
            self.send_json(200, write_config(self.server.config_path, config))
            return
        self.proxy_request()

    def is_admin_authorized(self):
        expected = "Basic " + base64.b64encode(
            f"{self.server.admin_user}:{self.server.admin_password}".encode("utf-8")
        ).decode("ascii")
        supplied = self.headers.get("Authorization", "")
        if secrets.compare_digest(supplied, expected):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="API Relay Admin"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Authentication required.")
        return False

    def supplied_api_key(self):
        return (
            bearer_token(self.headers.get("Authorization"))
            or self.headers.get("X-API-Key", "").strip()
            or self.headers.get("x-api-key", "").strip()
        )

    def authorize_api_key(self):
        config = self.config
        api_keys = config.get("api_keys") or {}
        if not api_keys:
            self.send_json(500, {"error": {"message": "Relay has no API keys configured."}})
            return ""

        supplied = self.supplied_api_key()
        for key, record in api_keys.items():
            if supplied and secrets.compare_digest(supplied, key) and record.get("enabled", True):
                return key

        self.send_json(401, {"error": {"message": "Invalid API key."}})
        return ""

    def read_body(self):
        content_length = int(self.headers.get("Content-Length", "0") or "0")
        if content_length <= 0:
            return b""
        return self.rfile.read(content_length)

    def read_json_body(self, default=None):
        body = self.read_body()
        if not body:
            return default
        return json.loads(body.decode("utf-8"))

    def resolve_route(self, config, payload, protocol):
        model_name = payload.get("model") if isinstance(payload, dict) else None
        model_route = config["models"].get(model_name) if model_name else None
        if model_route:
            if not model_route.get("enabled", True):
                raise ValueError(f"Model {model_name!r} is disabled.")
            provider_name = model_route.get("provider") or config.get("default_provider")
            upstream_model = model_route.get("model") or model_name
        else:
            provider_name = config.get("default_provider")
            upstream_model = model_name

        provider = config["providers"].get(provider_name) if provider_name else None
        if not provider:
            raise ValueError(f"No provider configured for model {model_name!r}.")
        if not provider.get("base_url"):
            raise ValueError(f"Provider {provider_name!r} has no base_url.")

        return provider_name, provider, upstream_model

    def build_upstream_headers(self, provider, body, protocol):
        headers = {}
        for name, value in self.headers.items():
            lower = name.lower()
            if lower in REQUEST_HEADERS_TO_SKIP or lower not in UPSTREAM_HEADER_ALLOWLIST:
                continue
            if body and lower == "content-type":
                continue
            headers[name] = value

        headers.setdefault("Accept", "application/json, text/event-stream")
        if body:
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(body))
        if provider.get("api_key"):
            if protocol == "anthropic":
                headers["x-api-key"] = provider["api_key"]
                headers.setdefault("anthropic-version", self.headers.get("anthropic-version", "2023-06-01"))
            else:
                headers["Authorization"] = "Bearer " + provider["api_key"]
        for name, value in (provider.get("headers") or {}).items():
            headers[name] = value
        return headers

    def proxy_with_curl(self, target_url, headers, body, method, api_key, protocol, payload, usage_context, original_model=None, incoming_format=None, streaming_conversion=False):
        incoming_format = incoming_format or protocol
        converting = incoming_format != protocol
        curl_headers = dict(headers)
        curl_headers.setdefault(
            "User-Agent",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36",
        )
        curl_headers.pop("Content-Length", None)

        command = [
            "curl",
            "-sS",
            "--no-buffer",
            "-i",
            "--max-time",
            str(self.server.upstream_timeout),
            "-X",
            method,
            target_url,
        ]
        for name, value in curl_headers.items():
            command.extend(["-H", f"{name}: {value}"])
        temp_path = None
        if method != "GET":
            fd, temp_path = tempfile.mkstemp(prefix="api-relay-body.", suffix=".json")
            with os.fdopen(fd, "wb") as handle:
                handle.write(body or b"")
            command.extend(["--data-binary", "@" + temp_path])

        process = None
        response_body = bytearray()
        stderr_body = b""
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            status, response_headers = self.read_curl_response_headers(process.stdout)
            content_type = response_headers.get("Content-Type", response_headers.get("content-type", ""))
            if streaming_conversion:
                # Send SSE headers immediately, then stream-convert upstream SSE
                # chunks as they arrive from curl's stdout.
                self.send_response(status if status < 400 else 200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.close_connection = True
                self.add_cors_headers()
                self.end_headers()
                resp_id = "resp_" + secrets.token_hex(12)
                model_name = payload.get("model") if isinstance(payload, dict) else ""
                try:
                    if streaming_conversion == "chat_to_responses":
                        stream_chat_to_responses_sse(self, process.stdout, status, resp_id, model_name)
                    elif streaming_conversion == "chat_to_anthropic":
                        stream_chat_to_anthropic_sse(self, process.stdout, status, "msg_" + secrets.token_hex(12), model_name)
                    elif streaming_conversion == "anthropic_to_openai":
                        stream_anthropic_to_openai_sse(self, process.stdout, status, "chatcmpl-" + secrets.token_hex(12), model_name)
                except _StreamClientDisconnected:
                    pass  # client gone; nothing more to write
                stderr_body = process.stderr.read() if process.stderr else b""
                process.wait(timeout=5)
                self.log_upstream_error(status, protocol, payload, b"", original_model)
                return
            sent_headers = False
            while True:
                chunk = process.stdout.read1(64 * 1024)
                if not chunk:
                    break
                response_body.extend(chunk)
                if not converting:
                    if not sent_headers:
                        self.send_response(status)
                        for name, value in response_headers.items():
                            lower = name.lower()
                            if lower in HOP_BY_HOP_HEADERS or lower == "content-length":
                                continue
                            self.send_header(name, value)
                        self.add_cors_headers()
                        self.end_headers()
                        sent_headers = True
                    try:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        raise _StreamClientDisconnected()
            if not converting and not sent_headers:
                self.send_response(status)
                for name, value in response_headers.items():
                    lower = name.lower()
                    if lower in HOP_BY_HOP_HEADERS or lower == "content-length":
                        continue
                    self.send_header(name, value)
                self.add_cors_headers()
                self.end_headers()
            stderr_body = process.stderr.read() if process.stderr else b""
            returncode = process.wait(timeout=5)
        finally:
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            if process and process.stdout:
                process.stdout.close()
            if process and process.stderr:
                process.stderr.close()
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)
        if returncode != 0:
            message = stderr_body.decode("utf-8", errors="replace").strip() or f"curl exited with {returncode}"
            self.log_message("curl_transport_error path=%s exit=%s stderr=%s", urllib.parse.urlsplit(self.path).path, returncode, message)
            if not response_body:
                self.log_upstream_error(502, protocol, payload, message.encode("utf-8"), original_model)
        if converting:
            converted_body, converted_content_type = maybe_convert_response_body(bytes(response_body), content_type, status, protocol, incoming_format)
            self.send_response(status)
            for name, value in response_headers.items():
                lower = name.lower()
                if lower in HOP_BY_HOP_HEADERS or lower in {"content-length", "content-type"}:
                    continue
                self.send_header(name, value)
            self.send_header("Content-Type", converted_content_type or "application/json")
            self.add_cors_headers()
            self.end_headers()
            self.wfile.write(converted_body)
            self.wfile.flush()
        self.log_upstream_error(status, protocol, payload, bytes(response_body), original_model)
        self.record_usage(api_key, protocol, bytes(response_body), content_type, status, usage_context)

    def read_curl_response_headers(self, stdout):
        while True:
            header_lines = []
            while True:
                line = stdout.readline()
                if not line:
                    raise RuntimeError("curl returned no response headers")
                if line in (b"\r\n", b"\n"):
                    break
                header_lines.append(line)
            header_blob = b"".join(header_lines)
            status, headers = parse_curl_header_block(header_blob)
            if status < 100 or status >= 200:
                return status, headers

    def record_usage(self, api_key, protocol, response_body, content_type, status, usage_context):
        config = self.config
        record = (config.get("api_keys") or {}).get(api_key)
        if not record:
            return
        usage = extract_usage(protocol, response_body, content_type)
        api_key_name = record.get("name", "unnamed")
        api_key_masked = mask_api_key(api_key)
        usage_record = {
            "id": secrets.token_hex(12),
            "created_at": utc_now(),
            "api_key": api_key,
            "api_key_name": api_key_name,
            "api_key_masked": api_key_masked,
            "api_key_label": f"{api_key_name} ({api_key_masked})",
            "protocol": protocol,
            "status": status,
            "request_path": urllib.parse.urlsplit(self.path).path,
        }
        usage_record.update(usage_context or {})
        usage_record.update({field: int(usage.get(field, 0) or 0) for field in TOKEN_COUNT_FIELDS})
        config.setdefault("token_usage", []).append(usage_record)
        config["token_usage"] = config["token_usage"][-MAX_TOKEN_USAGE_RECORDS:]
        if api_key in config.get("api_keys", {}):
            config["api_keys"][api_key].pop("usage", None)
        write_config(self.server.config_path, config)

    def log_upstream_error(self, status, protocol, payload, response_body, original_model=None):
        if status < 400:
            return
        model = payload.get("model") if isinstance(payload, dict) else None
        preview = response_body[:800].decode("utf-8", errors="replace").replace("\n", "\\n")
        self.log_message(
            "upstream_error status=%s protocol=%s path=%s original_model=%r model=%r summary=%s body=%s",
            status,
            protocol,
            urllib.parse.urlsplit(self.path).path,
            original_model,
            model,
            json.dumps(summarize_payload(payload), ensure_ascii=False, separators=(",", ":")),
            preview,
        )

    def proxy_request(self):
        api_key = self.authorize_api_key()
        if not api_key:
            return

        config = self.config
        incoming_format = request_format(self.path)
        upstream_format = incoming_format
        body = self.read_body()
        payload = None
        if body:
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_json(400, {"error": {"message": "Request body must be JSON."}})
                return

        try:
            original_model = payload.get("model") if isinstance(payload, dict) else None
            model_route = config["models"].get(original_model) if original_model else None
            provider_name, provider, upstream_model = self.resolve_route(config, payload or {}, incoming_format)
            upstream_format = provider.get("type", "openai")
            converting = incoming_format != upstream_format
            streaming_conversion = None
            usage_context = {
                "model_alias": original_model or "",
                "upstream_model": upstream_model or "",
                "provider": provider_name,
                "provider_type": upstream_format,
                "provider_base_url": provider.get("base_url", ""),
                "incoming_format": incoming_format,
                "upstream_format": upstream_format,
            }
            if isinstance(payload, dict):
                payload = dict(payload)
                if payload.get("model") and upstream_model:
                    payload["model"] = upstream_model
                # Capture the client's streaming intent before conversion overwrites it.
                client_streaming = bool(payload.get("stream"))
                if converting:
                    payload = convert_request_payload(payload, incoming_format, upstream_format)
                apply_model_request_settings(payload, model_route)
                normalize_minimax_thinking(payload, provider, model_route)
                # Streaming conversion is supported for selected directions over
                # curl. Keep stream=true upstream so we get real SSE chunks to
                # translate; otherwise force non-streaming.
                if converting and client_streaming and provider.get("transport") == "curl":
                    if incoming_format == "responses" and upstream_format == "openai":
                        streaming_conversion = "chat_to_responses"
                    elif incoming_format == "anthropic" and upstream_format == "openai":
                        streaming_conversion = "chat_to_anthropic"
                    elif incoming_format == "openai" and upstream_format == "anthropic":
                        streaming_conversion = "anthropic_to_openai"
                if converting and not streaming_conversion:
                    payload["stream"] = False
                elif streaming_conversion:
                    payload["stream"] = True
                body = json_bytes(payload)

            upstream_path = upstream_path_for_format(self.path, upstream_format, converting)
            target_url = target_url_for(provider["base_url"], upstream_path)
            headers = self.build_upstream_headers(provider, body, upstream_format)
            if provider.get("transport") == "curl":
                self.proxy_with_curl(target_url, headers, body, self.command, api_key, upstream_format, payload, usage_context, original_model, incoming_format, streaming_conversion=streaming_conversion)
                return

            request = urllib.request.Request(
                target_url,
                data=body if self.command != "GET" else None,
                headers=headers,
                method=self.command,
            )

            opener = urllib.request.build_opener()
            with opener.open(request, timeout=self.server.upstream_timeout) as response:
                content_type = response.headers.get("Content-Type", "")
                response_body = bytearray()
                if converting:
                    while True:
                        chunk = response.read(64 * 1024)
                        if not chunk:
                            break
                        response_body.extend(chunk)
                    converted_body, converted_content_type = maybe_convert_response_body(bytes(response_body), content_type, response.status, upstream_format, incoming_format)
                    self.send_response(response.status)
                    for name, value in response.headers.items():
                        lower = name.lower()
                        if lower in HOP_BY_HOP_HEADERS or lower in {"content-length", "content-type"}:
                            continue
                        self.send_header(name, value)
                    self.send_header("Content-Type", converted_content_type or "application/json")
                    self.add_cors_headers()
                    self.end_headers()
                    self.wfile.write(converted_body)
                    self.wfile.flush()
                else:
                    self.send_response(response.status)
                    for name, value in response.headers.items():
                        lower = name.lower()
                        if lower in HOP_BY_HOP_HEADERS or lower == "content-length":
                            continue
                        self.send_header(name, value)
                    self.add_cors_headers()
                    self.end_headers()
                    while True:
                        chunk = response.read(64 * 1024)
                        if not chunk:
                            break
                        response_body.extend(chunk)
                        self.wfile.write(chunk)
                        self.wfile.flush()
                self.log_upstream_error(response.status, upstream_format, payload, bytes(response_body), original_model)
                self.record_usage(api_key, upstream_format, bytes(response_body), content_type, response.status, usage_context)
        except urllib.error.HTTPError as error:
            content_type = error.headers.get("Content-Type", "")
            response_body = bytearray()
            self.send_response(error.code)
            for name, value in error.headers.items():
                lower = name.lower()
                if lower in HOP_BY_HOP_HEADERS or lower == "content-length":
                    continue
                self.send_header(name, value)
            self.add_cors_headers()
            self.end_headers()
            while True:
                chunk = error.read(64 * 1024)
                if not chunk:
                    break
                response_body.extend(chunk)
                try:
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    raise _StreamClientDisconnected()
            self.log_upstream_error(error.code, upstream_format, payload, bytes(response_body), original_model)
            self.record_usage(api_key, upstream_format, bytes(response_body), content_type, error.code, usage_context)
        except _StreamClientDisconnected:
            return
        except Exception as error:
            traceback.print_exc()
            try:
                self.send_json(502, {"error": {"message": str(error)}})
            except (BrokenPipeError, ConnectionResetError):
                return


def main():
    parser = argparse.ArgumentParser(description="OpenAI/Anthropic API relay")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8094")))
    parser.add_argument("--config", default=os.environ.get("API_RELAY_CONFIG", "config.json"))
    parser.add_argument("--upstream-timeout", type=int, default=600)
    parser.add_argument("--admin-user", default=os.environ.get("API_RELAY_ADMIN_USER", "admin"))
    parser.add_argument("--admin-password", default=os.environ.get("API_RELAY_ADMIN_PASSWORD", "change-me"))
    args = parser.parse_args()

    write_config(args.config, load_config(args.config))
    server = ThreadingHTTPServer((args.host, args.port), ApiRelayHandler)
    server.config_path = args.config
    server.upstream_timeout = args.upstream_timeout
    server.admin_user = args.admin_user
    server.admin_password = args.admin_password
    print(f"api-relay listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
