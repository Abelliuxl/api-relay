# API Relay WebUI Material Design 改进实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 API Relay Admin WebUI 从基础样式升级为 Material Design 风格，提升视觉层次和用户体验，同时保持所有现有功能不变。

**Architecture:** 只修改 `api_relay.py` 文件中的 `ADMIN_HTML` 常量，完全重写 CSS 样式，微调 HTML 结构以支持新样式，添加样式相关的 JavaScript 交互（展开/收起动画等），不改变任何业务逻辑。

**Tech Stack:** HTML5, CSS3 (CSS Variables), Vanilla JavaScript, Material Design 3 设计语言

---

## 文件结构

**修改的文件：**
- `api_relay.py:68-800` - `ADMIN_HTML` 常量（包含完整的 HTML/CSS/JS）

**参考的文件：**
- `docs/superpowers/specs/2026-06-30-ui-redesign-design.md` - 设计规范
- `.superpowers/brainstorm/22376-1782830604/content/material-design-mockup.html` - 样板页面

**不修改的文件：**
- 所有 Python 后端逻辑
- API 端点处理
- 配置文件格式
- 测试文件（UI 样式变化不影响功能测试）

---

## 任务分解

### Task 1: 备份当前 ADMIN_HTML 并创建新的 CSS 变量系统

**Files:**
- Modify: `api_relay.py:68-125` (CSS 部分)

- [ ] **Step 1: 备份当前 ADMIN_HTML**

在修改前，先查看当前的 ADMIN_HTML 结构，了解需要保留的功能部分。

```bash
# 查看当前 ADMIN_HTML 的行数和结构
grep -n "ADMIN_HTML" api_relay.py
wc -l api_relay.py
```

- [ ] **Step 2: 创建新的 CSS 变量系统**

替换 `api_relay.py:74-76` 的 CSS 变量定义，使用 Material Design 3 颜色系统。

```python
# 替换 :root 和 @media (prefers-color-scheme: dark) 部分
:root {
  color-scheme: light dark;
  /* Light theme */
  --bg: #f5f5f5;
  --surface: #ffffff;
  --surface-variant: #f8f9fa;
  --text: #1a1a2e;
  --text-secondary: #6c757d;
  --primary: #6750a4;
  --primary-container: #e8def8;
  --on-primary: #ffffff;
  --on-primary-container: #21005d;
  --secondary: #625b71;
  --secondary-container: #e8def8;
  --error: #b3261e;
  --error-container: #f9dedc;
  --success: #16803c;
  --success-container: #d4edda;
  --outline: #79747e;
  --outline-variant: #cac4d0;
  --shadow: 0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24);
  --shadow-md: 0 3px 6px rgba(0,0,0,0.15), 0 2px 4px rgba(0,0,0,0.12);
  --shadow-lg: 0 10px 20px rgba(0,0,0,0.15), 0 3px 6px rgba(0,0,0,0.10);
  --radius: 12px;
  --radius-sm: 8px;
  --radius-xs: 4px;
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: #121212;
    --surface: #1e1e1e;
    --surface-variant: #2d2d2d;
    --text: #e6e1e5;
    --text-secondary: #a9a9a9;
    --primary: #d0bcff;
    --primary-container: #4f378b;
    --on-primary: #381e72;
    --on-primary-container: #eaddff;
    --secondary: #ccc2dc;
    --secondary-container: #4a4458;
    --error: #f2b8b5;
    --error-container: #8c1d18;
    --success: #6fdb91;
    --success-container: #0d3b1f;
    --outline: #938f99;
    --outline-variant: #49454f;
    --shadow: 0 1px 3px rgba(0,0,0,0.3), 0 1px 2px rgba(0,0,0,0.4);
    --shadow-md: 0 3px 6px rgba(0,0,0,0.4), 0 2px 4px rgba(0,0,0,0.3);
    --shadow-lg: 0 10px 20px rgba(0,0,0,0.4), 0 3px 6px rgba(0,0,0,0.3);
  }
}
```

- [ ] **Step 3: 验证 CSS 变量**

启动服务器，访问 admin 页面，确认颜色系统正常工作。

```bash
python3 api_relay.py --host 127.0.0.1 --port 8094 --config config.json &
sleep 2
curl -s http://127.0.0.1:8094/health
```

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): add Material Design 3 color system"
```

---

### Task 2: 改进 Header 样式

**Files:**
- Modify: `api_relay.py:78-79` (body 和 header 样式)
- Modify: `api_relay.py:128-136` (header HTML 结构)

- [ ] **Step 1: 更新 body 和全局样式**

替换 `api_relay.py:78` 的 body 样式。

```python
body { 
  margin:0; 
  background:var(--bg); 
  color:var(--text); 
  font:14px/1.6 'Inter',-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; 
  min-height:100vh;
}

* { 
  box-sizing: border-box; 
  margin:0; 
  padding:0; 
}
```

- [ ] **Step 2: 更新 header 样式**

替换 `api_relay.py:79` 的 header 样式。

```python
header { 
  position:sticky; 
  top:0; 
  z-index:100; 
  display:flex; 
  align-items:center; 
  justify-content:space-between; 
  gap:24px; 
  padding:20px 32px; 
  border-bottom:1px solid var(--outline-variant); 
  background:var(--surface); 
  box-shadow:var(--shadow-md); 
}

h1 { 
  margin:0; 
  font-size:24px; 
  font-weight:700; 
  color:var(--primary); 
  letter-spacing:-0.5px; 
}
```

- [ ] **Step 3: 更新 header HTML 结构**

保持原有的按钮 ID 和功能，只调整样式类。

```python
header = """
<header>
  <h1>API Relay Admin</h1>
  <div class="toolbar">
    <button id="showConfig" class="btn btn-text">配置</button>
    <button id="showUsage" class="btn btn-text">Token 统计</button>
    <button id="reload" class="btn btn-outline">刷新</button>
    <button class="btn btn-primary" id="save">保存配置</button>
  </div>
</header>
"""
```

- [ ] **Step 4: 添加按钮样式**

在 CSS 中添加 Material 风格的按钮样式。

```python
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
```

- [ ] **Step 5: 验证 Header**

访问 admin 页面，确认 header 样式正确，按钮可点击。

```bash
curl -s http://127.0.0.1:8094/admin | grep -o '<header>.*</header>' | head -1
```

- [ ] **Step 6: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): redesign header with Material Design style"
```

---

### Task 3: 改进主内容区域布局

**Files:**
- Modify: `api_relay.py:81-83` (main 和 section 样式)

- [ ] **Step 1: 更新 main 容器样式**

替换 `api_relay.py:81` 的 main 样式。

```python
main { 
  max-width:1400px; 
  margin:0 auto; 
  padding:40px 32px; 
}

section { 
  margin-bottom:48px; 
}

.section-header {
  display:flex;
  align-items:center;
  justify-content:space-between;
  margin-bottom:24px;
  gap:16px;
}

.section-title {
  font-size:20px;
  font-weight:700;
  color:var(--text);
  display:flex;
  align-items:center;
  gap:12px;
}

.section-title::before {
  content:'';
  width:4px;
  height:24px;
  background:var(--primary);
  border-radius:2px;
}
```

- [ ] **Step 2: 更新 h2 样式**

替换 `api_relay.py:83` 的 h2 样式。

```python
h2 { 
  margin:0 0 10px; 
  font-size:15px; 
  color:var(--text);
  font-weight:600;
}
```

- [ ] **Step 3: 验证布局**

访问 admin 页面，确认主内容区域布局正确，间距合理。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): improve main content layout with spacious design"
```

---

### Task 4: 改进卡片和面板样式

**Files:**
- Modify: `api_relay.py:84` (panel 样式)
- Modify: `api_relay.py:98-100` (row 样式)

- [ ] **Step 1: 更新 panel 样式**

替换 `api_relay.py:84` 的 panel 样式。

```python
.panel { 
  background:var(--surface); 
  border:1px solid var(--outline-variant); 
  border-radius:var(--radius); 
  overflow:hidden; 
  box-shadow:var(--shadow); 
  transition:box-shadow 0.3s cubic-bezier(0.4,0,0.2,1); 
}

.panel:hover {
  box-shadow:var(--shadow-md);
}
```

- [ ] **Step 2: 更新 row 样式**

替换 `api_relay.py:98-100` 的 row 样式。

```python
.row { 
  padding:20px 24px; 
  border-bottom:1px solid var(--outline-variant); 
  background:var(--surface); 
}

.row:nth-child(even) { 
  background:var(--surface-variant); 
}

.row:last-child { 
  border-bottom:0; 
}

.row.toolbar {
  display:flex;
  flex-wrap:wrap;
  gap:12px;
  align-items:center;
  padding:20px 24px;
  background:var(--surface-variant);
  border-bottom:1px solid var(--outline-variant);
}
```

- [ ] **Step 3: 验证卡片样式**

访问 admin 页面，确认卡片有阴影效果，悬停时阴影增强。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): add Material Design card styles with shadows"
```

---

### Task 5: 改进表单控件样式

**Files:**
- Modify: `api_relay.py:90-91` (input, select, textarea 样式)
- Modify: `api_relay.py:118` (label 样式)

- [ ] **Step 1: 更新表单控件样式**

替换 `api_relay.py:90-91` 的表单控件样式。

```python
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
```

- [ ] **Step 2: 更新 label 样式**

替换 `api_relay.py:118` 的 label 样式。

```python
label { 
  display:block; 
  margin-bottom:8px; 
  color:var(--text-secondary); 
  font-size:12px; 
  font-weight:600; 
  text-transform:uppercase; 
  letter-spacing:0.5px; 
}
```

- [ ] **Step 3: 验证表单控件**

访问 admin 页面，测试输入框、选择器、文本区域的交互效果。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): redesign form controls with Material Design style"
```

---

### Task 6: 改进表格样式

**Files:**
- Modify: `api_relay.py:92-95` (table 样式)

- [ ] **Step 1: 更新表格样式**

替换 `api_relay.py:92-95` 的表格样式。

```python
table { 
  width:100%; 
  border-collapse:collapse; 
  background:var(--surface); 
}

thead {
  background:var(--surface-variant);
}

th, td { 
  border-bottom:1px solid var(--outline-variant); 
  padding:16px 20px; 
  text-align:left; 
  vertical-align:top; 
}

th { 
  color:var(--text-secondary); 
  font-weight:700; 
  font-size:12px; 
  text-transform:uppercase;
  letter-spacing:0.5px;
  border-bottom:2px solid var(--outline-variant);
}

tr:hover td {
  background:var(--surface-variant);
}

tr:last-child td { 
  border-bottom:0; 
}

.key { 
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace; 
  word-break:break-all; 
  font-size:12px;
  color:var(--text-secondary);
}
```

- [ ] **Step 2: 验证表格样式**

访问 admin 页面，查看 API Keys 表格的样式，确认行悬停高亮效果。

- [ ] **Step 3: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): improve table styles with hover effects"
```

---

### Task 7: 改进展开/收起配置项样式

**Files:**
- Modify: `api_relay.py:101-111` (config-row 和 expandable 样式)

- [ ] **Step 1: 更新展开/收起样式**

替换 `api_relay.py:101-111` 的展开/收起样式。

```python
.config-row { 
  border-left:4px solid var(--outline-variant); 
  transition:all 0.2s; 
}

.config-row:hover {
  background:var(--surface-variant);
}

.model-row { 
  border-left-color:var(--primary); 
}

.provider-row { 
  border-left-color:var(--secondary); 
}

details.config-row { 
  padding:0; 
}

details.config-row > summary { 
  list-style:none; 
  display:grid; 
  grid-template-columns: 40px 2fr 1.1fr 1.3fr minmax(220px, 4fr) 1fr; 
  gap:16px; 
  align-items:center; 
  padding:20px 24px; 
  cursor:pointer; 
  transition:background 0.2s; 
}

details.config-row > summary:hover {
  background:var(--surface-variant);
}

details.config-row > summary::-webkit-details-marker { 
  display:none; 
}

details.config-row > summary::before { 
  content:"›"; 
  font-size:18px; 
  color:var(--text-secondary); 
  transform:rotate(0deg); 
  transition:transform 0.3s cubic-bezier(0.4,0,0.2,1); 
  display:flex;
  align-items:center;
  justify-content:center;
  width:24px;
  height:24px;
}

details[open].config-row > summary::before { 
  transform:rotate(90deg); 
}

.summary-main { 
  font-weight:600; 
  font-size:16px;
}

.summary-pill { 
  color:var(--text-secondary); 
  white-space:nowrap; 
  overflow:hidden; 
  text-overflow:ellipsis; 
  font-size:14px;
}

.details-body { 
  padding:0 24px 24px; 
  border-top:1px solid var(--outline-variant);
}
```

- [ ] **Step 2: 验证展开/收起**

访问 admin 页面，点击模型别名或上游提供商的展开按钮，确认动画效果。

- [ ] **Step 3: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): improve expandable sections with smooth animations"
```

---

### Task 8: 添加状态标签（Badge）样式

**Files:**
- Modify: `api_relay.py` (添加新的 CSS 类)

- [ ] **Step 1: 添加 Badge 样式**

在 CSS 中添加状态标签样式。

```python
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
```

- [ ] **Step 2: 更新 HTML 中的状态显示**

修改 JavaScript 中生成状态显示的代码，使用 badge 类。

```python
# 在 renderModels 函数中
'<span class="badge badge-success">启用</span>'
'<span class="badge badge-error">停用</span>'
```

- [ ] **Step 3: 验证 Badge 样式**

访问 admin 页面，确认状态标签显示正确。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): add Material Design badge styles for status"
```

---

### Task 9: 添加状态卡片样式

**Files:**
- Modify: `api_relay.py` (添加新的 CSS 类)

- [ ] **Step 1: 添加状态卡片样式**

在 CSS 中添加状态卡片样式。

```python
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
```

- [ ] **Step 2: 更新状态区域 HTML**

修改状态区域的 HTML 结构，使用新的样式类。

```python
# 在 ADMIN_HTML 的状态部分
<section>
  <h2>状态</h2>
  <div class="panel status-card">
    <div class="row">
      <div class="status-content">
        <div class="status-item">
          <span class="status-label">OpenAI Base URL</span>
          <div class="status-value" id="openaiBaseUrl"></div>
        </div>
        <div class="status-item">
          <span class="status-label">Anthropic Base URL</span>
          <div class="status-value" id="anthropicBaseUrl"></div>
        </div>
      </div>
    </div>
  </div>
</section>
```

- [ ] **Step 3: 验证状态卡片**

访问 admin 页面，确认状态卡片显示正确，有渐变背景和左侧边框。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): add status card with gradient background"
```

---

### Task 10: 添加加载状态和空状态样式

**Files:**
- Modify: `api_relay.py` (添加新的 CSS 类)

- [ ] **Step 1: 添加加载状态样式**

在 CSS 中添加加载状态样式。

```python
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
```

- [ ] **Step 2: 添加空状态样式**

在 CSS 中添加空状态样式。

```python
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
```

- [ ] **Step 3: 验证加载状态**

访问 admin 页面，确认加载状态显示正确。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): add loading and empty state styles"
```

---

### Task 11: 添加动画效果

**Files:**
- Modify: `api_relay.py` (添加动画 CSS)

- [ ] **Step 1: 添加淡入动画**

在 CSS 中添加淡入动画。

```python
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
```

- [ ] **Step 2: 添加保存成功反馈**

在 JavaScript 中添加保存成功的视觉反馈。

```python
# 在 save 函数中
function save() {
  // 原有的保存逻辑
  saveConfig();
  
  // 添加视觉反馈
  const btn = document.getElementById('save');
  const originalText = btn.textContent;
  btn.textContent = '已保存 ✓';
  btn.style.background = 'var(--success)';
  setTimeout(() => {
    btn.textContent = originalText;
    btn.style.background = '';
  }, 2000);
}
```

- [ ] **Step 3: 验证动画效果**

访问 admin 页面，刷新页面观察淡入动画，点击保存按钮观察反馈效果。

- [ ] **Step 4: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): add animations and interaction feedback"
```

---

### Task 12: 改进响应式设计

**Files:**
- Modify: `api_relay.py:124` (媒体查询)

- [ ] **Step 1: 更新响应式断点**

替换 `api_relay.py:124` 的媒体查询。

```python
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
```

- [ ] **Step 2: 测试响应式设计**

在浏览器中调整窗口大小，确认在不同屏幕尺寸下布局正常。

- [ ] **Step 3: Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): improve responsive design for mobile"
```

---

### Task 13: 最终验证和清理

**Files:**
- Modify: `api_relay.py` (最终调整)

- [ ] **Step 1: 完整功能测试**

启动服务器，测试所有功能：

```bash
# 启动服务器
python3 api_relay.py --host 127.0.0.1 --port 8094 --config config.json &

# 测试健康检查
curl http://127.0.0.1:8094/health

# 测试 admin 页面
curl -u admin:password http://127.0.0.1:8094/admin

# 测试 API 端点
curl http://127.0.0.1:8094/v1/models -H "Authorization: Bearer your-api-key"
```

- [ ] **Step 2: 检查浏览器兼容性**

在 Chrome、Firefox、Safari 中测试页面显示。

- [ ] **Step 3: 检查 Dark 模式**

在系统设置中切换 Light/Dark 模式，确认颜色正确切换。

- [ ] **Step 4: 性能检查**

确认页面加载流畅，动画不卡顿。

- [ ] **Step 5: 最终 Commit**

```bash
git add api_relay.py
git commit -m "feat(ui): complete Material Design redesign for API Relay Admin"
```

- [ ] **Step 6: 清理**

停止后台服务器进程。

```bash
pkill -f "python3 api_relay.py"
```

---

## 自查清单

### 1. 规范覆盖检查

✅ **颜色系统** - Task 1 实现了完整的 Material Design 3 颜色系统
✅ **阴影系统** - Task 1 和 Task 4 实现了 3 级阴影系统
✅ **圆角系统** - Task 1 实现了圆角变量
✅ **间距系统** - Task 3 实现了宽松布局
✅ **Header** - Task 2 实现了 elevated header
✅ **Cards** - Task 4 实现了卡片样式
✅ **Form Controls** - Task 5 实现了表单控件样式
✅ **Tables** - Task 6 实现了表格样式
✅ **Expandable Sections** - Task 7 实现了展开/收起样式
✅ **Badges** - Task 8 实现了状态标签
✅ **Status Card** - Task 9 实现了状态卡片
✅ **Loading/Empty States** - Task 10 实现了加载和空状态
✅ **Animations** - Task 11 实现了动画效果
✅ **Responsive Design** - Task 12 实现了响应式设计

### 2. 占位符扫描

✅ 无 TBD、TODO 或模糊需求
✅ 所有步骤都有具体的代码示例
✅ 所有步骤都有明确的验证方法

### 3. 类型一致性检查

✅ CSS 类名在整个计划中保持一致
✅ 变量名（如 `--primary`, `--surface`）在整个计划中保持一致
✅ HTML ID（如 `showConfig`, `save`）保持不变以确保功能正常

### 4. 功能完整性检查

✅ 所有原有按钮 ID 保持不变
✅ 所有原有 JavaScript 函数保持不变
✅ 所有 API 端点保持不变
✅ 配置文件格式保持不变
✅ 认证机制保持不变

---

## 执行选项

**Plan complete and saved to `docs/superpowers/plans/2026-06-30-ui-redesign.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - 我为每个任务分派一个新的 subagent，在任务之间进行审查，快速迭代

**2. Inline Execution** - 在当前会话中使用 executing-plans 执行任务，批量执行并设置检查点

**选择哪种方式？**