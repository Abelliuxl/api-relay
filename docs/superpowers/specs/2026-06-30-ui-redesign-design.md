# API Relay WebUI 改进设计规范

## 概述

将 API Relay Admin WebUI 从当前的基础样式升级为 Material Design 风格，提升视觉层次和用户体验，同时保持所有现有功能不变。

## 设计目标

1. **视觉现代化** - 采用 Material Design 3 设计语言
2. **提升层次感** - 通过阴影、卡片、间距建立清晰的信息架构
3. **改善交互体验** - 更好的按钮状态、表单控件、动画反馈
4. **保持功能完整** - 不改变任何现有功能逻辑
5. **响应式设计** - 支持桌面端和移动端

## 设计规范

### 1. 颜色系统

#### Light 主题
```css
--bg: #f5f5f5                    /* 页面背景 */
--surface: #ffffff                /* 卡片/面板背景 */
--surface-variant: #f8f9fa        /* 次级表面 */
--text: #1a1a2e                   /* 主文本 */
--text-secondary: #6c757d         /* 次要文本 */
--primary: #6750a4                /* 主色调 */
--primary-container: #e8def8      /* 主色调容器 */
--error: #b3261e                  /* 错误色 */
--success: #16803c                /* 成功色 */
--outline: #79747e                /* 边框色 */
--outline-variant: #cac4d0        /* 次级边框 */
```

#### Dark 主题
```css
--bg: #121212
--surface: #1e1e1e
--surface-variant: #2d2d2d
--text: #e6e1e5
--text-secondary: #a9a9a9
--primary: #d0bcff
--primary-container: #4f378b
--error: #f2b8b5
--success: #6fdb91
--outline: #938f99
--outline-variant: #49454f
```

### 2. 阴影系统

```css
--shadow: 0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24);
--shadow-md: 0 3px 6px rgba(0,0,0,0.15), 0 2px 4px rgba(0,0,0,0.12);
--shadow-lg: 0 10px 20px rgba(0,0,0,0.15), 0 3px 6px rgba(0,0,0,0.10);
```

### 3. 圆角系统

```css
--radius: 12px      /* 卡片 */
--radius-sm: 8px    /* 按钮、输入框 */
--radius-xs: 4px    /* 小元素 */
```

### 4. 间距系统

- 页面内边距: 40px 32px
- 卡片内边距: 24px
- 区块间距: 48px
- 元素间距: 24px
- 表单控件高度: 48px (min-height)

## 组件规范

### 1. Header（顶部导航）

**改进点：**
- 添加 `box-shadow: var(--shadow-md)` 提升层次
- 标题使用主色调，增加字重
- 按钮组使用 Material 按钮样式

**结构：**
```html
<header class="header">
  <div class="header-content">
    <h1 class="header-title">API Relay Admin</h1>
    <div class="header-actions">
      <button class="btn btn-text">配置</button>
      <button class="btn btn-text">Token 统计</button>
      <button class="btn btn-outline">刷新</button>
      <button class="btn btn-primary">保存配置</button>
    </div>
  </div>
</header>
```

### 2. Cards（卡片容器）

**改进点：**
- 使用 `border-radius: 12px` 圆角
- 添加 `box-shadow: var(--shadow)` 阴影
- 悬停时阴影增强
- 卡片头部使用 `surface-variant` 背景

**类型：**
- 普通卡片：配置区域容器
- 状态卡片：带渐变背景和左侧边框
- 可展开卡片：带展开/收起动画

### 3. Form Controls（表单控件）

**改进点：**
- 输入框高度增加到 48px
- 边框宽度增加到 2px
- 焦点状态：主色调边框 + 容器阴影
- 悬停状态：边框颜色变化
- 选择器使用自定义下拉箭头

**样式：**
```css
.form-control {
  padding: 14px 16px;
  border: 2px solid var(--outline-variant);
  border-radius: var(--radius-sm);
  min-height: 48px;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

.form-control:focus {
  border-color: var(--primary);
  box-shadow: 0 0 0 3px var(--primary-container);
}
```

### 4. Buttons（按钮）

**类型：**
- `btn-primary`：主操作按钮，带阴影和悬停提升效果
- `btn-outline`：次要操作，边框样式
- `btn-text`：文本按钮，用于导航
- `btn-danger`：危险操作，使用错误色

**交互状态：**
- 悬停：阴影增强，微弱上移
- 点击：涟漪效果（通过 ::after 伪元素实现）
- 禁用：降低透明度

### 5. Tables（表格）

**改进点：**
- 表头使用 `surface-variant` 背景
- 表头文字大写、加粗
- 行悬停高亮
- 单元格内边距增加到 16px 20px
- Key 字段使用等宽字体

### 6. Badges（状态标签）

**类型：**
- `badge-success`：启用状态
- `badge-error`：禁用/错误状态
- `badge-primary`：主要标识

**样式：**
- 圆角：20px（胶囊形状）
- 内边距：6px 12px
- 字体：12px，600 字重

### 7. Expandable Sections（可展开区域）

**改进点：**
- 左侧边框颜色区分不同类型
- 展开/收起动画（transform: rotate）
- 内容区域带平滑过渡
- 点击整个头部区域触发展开

## 布局规范

### 整体布局

- 最大宽度：1400px
- 居中显示
- 宽松的内边距和间距

### 响应式断点

```css
@media (max-width: 1200px) {
  .grid-4 { grid-template-columns: repeat(2, 1fr); }
}

@media (max-width: 900px) {
  .grid-3, .grid-2 { grid-template-columns: 1fr; }
  .header-content { flex-direction: column; }
}
```

## 动画规范

### 过渡时间

- 快速交互：0.2s
- 展开/收起：0.3s
- 页面加载：0.3s + 延迟

### 缓动函数

```css
--ease-standard: cubic-bezier(0.4, 0, 0.2, 1);
--ease-decelerate: cubic-bezier(0.0, 0.0, 0.2, 1);
--ease-accelerate: cubic-bezier(0.4, 0.0, 1, 1);
```

### 动画效果

1. **fadeIn** - 元素淡入 + 上移
2. **expand** - 展开区域高度变化
3. **ripple** - 按钮点击涟漪效果
4. **shadow** - 阴影层次变化

## 不变的功能

以下功能完全保持不变：

1. **配置管理**
   - 模型别名的增删改查
   - 上游提供商的配置
   - API Key 的管理
   - 配置的保存和加载

2. **数据展示**
   - Token 使用统计
   - 请求明细记录
   - 筛选和分组功能

3. **交互逻辑**
   - 展开/收起配置项
   - 表单验证
   - 错误提示
   - 状态更新

4. **API 端点**
   - 所有 admin API 保持不变
   - 配置文件格式不变
   - 认证机制不变

## 实现范围

### 修改的文件

- `api_relay.py` 中的 `ADMIN_HTML` 常量

### 修改内容

1. **CSS 样式** - 完全重写，采用 Material Design 风格
2. **HTML 结构** - 微调以支持新样式，保持语义不变
3. **JavaScript** - 仅添加样式相关的交互（展开/收起动画等），不改变业务逻辑

### 不修改的内容

1. Python 后端逻辑
2. API 端点处理
3. 配置文件格式
4. 数据存储逻辑
5. 认证和授权机制

## 验证标准

1. **视觉验证** - 对比样板页面，确保样式一致
2. **功能验证** - 所有原有功能正常工作
3. **响应式验证** - 在不同屏幕尺寸下正常显示
4. **主题验证** - Light 和 Dark 模式都正常工作
5. **性能验证** - 页面加载和交互响应流畅

## 参考资源

- 样板页面：`.superpowers/brainstorm/22376-1782830604/content/material-design-mockup.html`
- Material Design 3 规范：https://m3.material.io/
- 当前实现：`api_relay.py` 中的 `ADMIN_HTML` 常量（第 68-800 行）
