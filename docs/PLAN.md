# IPC Lookup 开发规划

> 目标：一个双击即用、秒开、像 Everything 一样即输即搜的 IPC 分类号查询桌面程序，开源发布。

## 1. 产品定义

| 项目 | 内容 |
|---|---|
| 名称 | IPC Lookup（中文名：IPC 分类号查询） |
| 平台 | Windows 10 1803+ / 11（x64；后续可出 arm64） |
| 形态 | 单文件 exe，绿色免安装，无需运行时安装 |
| 数据 | IPC 分类表（A～H 共 8 部，当前版本 2026.01，80,281 条） |
| 核心体验 | 输入号码或关键词 → 即时出清单 → 点击号码 → 显示 0 点组至上点组的逐级归属链 |

## 2. 功能清单

### v1.0（首发）

- 启动即用：无安装、无外部依赖、无配置文件也能跑
- 版本下拉：数据内自带 `version` 字段，自动列出可用版本并限定搜索范围
- 搜索：号码前缀 / 号码片段 / 中文关键词，号码命中优先，结果高亮
- 层级链：点任意号码，右侧按 0 点组 → N 点组阶梯展示上点组链，链上任意一级可跳转
- 组标题行（无号码的导引标题，如「犁」「耙」）单独展示并标注其下辖首号
- 导出：当前筛选结果 / 全量，JSON、CSV、SQLite 任选
- 细节：单实例运行、窗口尺寸与位置记忆、`Esc` 清空、`↑↓` 选择
- 关于页：版本、数据版本、数据来源说明

### v1.1（后续）

- 托盘常驻 + 全局热键唤起（Ctrl+Shift+I）
- 搜索历史、常用号码收藏
- 多数据版本共存与切换
- 结果条目右键复制号码 / 名称

## 3. 技术栈方案（三选一，待定）

本机现状：Python 3.13、Node 可用；Go / .NET / Rust 均未安装。

| 方案 | exe 体积 | 冷启动 | 界面 | 开发机依赖 | 备注 |
|---|---|---|---|---|---|
| **A. Go + Wails v2**（推荐） | ~10 MB 单文件 | 0.2～0.5 s | 直接复用现有 HTML/CSS/JS | Go 工具链（zip 解压即用） | 单文件交叉编译、GitHub Actions 友好，最贴近 Everything 体验 |
| B. Python + pywebview + PyInstaller | ~25 MB | 1～2 s | 复用现有 HTML | 无需新装（本机已有 Python） | 上手最快，但体积与冷启动不如 A |
| C. C# .NET 8 + WebView2/WinForms | ~15 MB | 0.5 s | 复用 HTML 或 XAML 重写 | .NET 8 SDK | 原生窗口体验好，界面若 XAML 重写则与现有视觉不一致 |

三个方案均依赖系统 WebView2 运行时：Win10 1803+ 与 Win11 自带；Win7 不支持（如需支持 Win7 只能选 C 并全部用原生控件）。

## 4. 目录结构（以方案 A 为例，开源通用布局）

```
ipc-lookup/
├── README.md                  # 英文主文档
├── README.zh-CN.md            # 中文说明
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── .gitignore
├── .gitattributes
├── .editorconfig
├── .github/
│   └── workflows/
│       ├── build.yml          # push / PR 构建与测试
│       └── release.yml        # tag 触发：构建 exe → 上传 Release
├── build/                     # 打包资源：appicon.png、manifest、info.json
├── cmd/
│   └── ipc-lookup/
│       └── main.go            # 入口：窗口、单实例、托盘
├── internal/
│   ├── dataset/               # 数据集加载、版本管理、内存索引
│   ├── search/                # 号码/关键词匹配、上点组链推导
│   ├── exporter/              # JSON / CSV / SQLite 导出
│   └── config/                # 窗口状态、用户配置（%APPDATA%）
├── frontend/                  # 界面（现有 HTML/CSS/JS 迁移）
│   ├── index.html
│   ├── style.css
│   └── app.js
├── data/
│   ├── ipc_2026.01.json.gz    # 随程序内嵌（go:embed）
│   └── schema.md              # 数据集字段说明
├── scripts/
│   ├── export_dataset.py      # 从 PostgreSQL 导出数据集
│   └── build.ps1              # 本地一键构建
├── docs/
│   ├── PLAN.md                # 本文件
│   ├── ARCHITECTURE.md
│   └── screenshots/
└── tests/
```

## 5. 数据方案

### 5.1 数据集格式（开源通用 JSON）

```json
{
  "schema": 1,
  "version": "2026.01",
  "source": "IPC 2026.01 (WIPO)",
  "generated_at": "2026-12-04T…",
  "count": 80281,
  "parts": ["A","B","C","D","E","F","G","H"],
  "records": [
    { "part": "A", "ipc": "A01B1/02", "point": ".", "name": "锹；铲[2006.01]" }
  ]
}
```

- 已生成：`data/ipc_2026.01.json`（8.75 MiB）、`data/ipc_2026.01.json.gz`（1.71 MiB）
- 新增版本：`scripts/export_dataset.py --version 2025.01 --table ipc_202501` 再跑一次即可

### 5.2 分发策略（待确认）

- 方案 1：数据编译进 exe（`go:embed` 压缩包），查询时解压到内存，启动读入 8 万条约 60～120 ms
- 方案 2：exe 旁放 `data/` 目录，用户可自行替换数据，仓库体积更小
- 方案 3：转 SQLite 单文件随程序分发，便于未来扩到更多版本与全文检索

### 5.3 导出

导出当前筛选结果或全量，支持 JSON / CSV / SQLite，文件默认落在用户选择的目录，字段与数据集一致。

## 6. 搜索与层级链逻辑

- 匹配：号码 `包含` 查询（大小写不敏感，忽略空格）；未命中号码时按名称 `包含` 匹配
- 排序：号码命中在前，名称命中在后，组内保持原始表序
- 层级链推导：给定记录 R（点深度 d），在同一小类（`ipc` 前 4 位）内向前扫描，
  依次取最近一条 `depth = d-1, d-2, …, 0` 的记录，即为 R 的上点组链
- 性能：全量 8 万条读入内存，线性扫描约 10～20 ms；后续可加倒排索引优化到 O(1)

## 7. 里程碑

| 阶段 | 内容 | 产出 |
|---|---|---|
| M1 | 数据集导出与 schema 定稿 | `data/ipc_2026.01.json.gz`、`data/schema.md` |
| M2 | 项目骨架、README、LICENSE、CI 空跑 | 可 `git init` 推送的仓库 |
| M3 | 界面迁移（现有 HTML 拆分为前端工程） | 窗口内可运行的界面 |
| M4 | 搜索、层级链、版本切换接入真实数据 | 功能完整的内测版 |
| M5 | 导出功能、窗口记忆、单实例、关于页 | 功能冻结 |
| M6 | 打包 exe、图标、版本信息、体积与冷启动调优 | 首个 release 产物 |
| M7 | GitHub Actions 出包、Release 文档、截图 | 可发布的开源仓库 |

## 8. 风险与注意事项

1. **数据版权**：IPC 分类表由 WIPO 维护，数据随仓库公开分发前需确认使用条款；稳妥做法是仓库只放导出脚本 + 少量示例数据，完整数据由用户自行生成（README 中说明）。
2. **WebView2 依赖**：Win10 1803 以下无运行时；README 需注明系统要求，必要时提供离线安装包链接。
3. **杀毒误报**：未签名 exe 可能被杀软误判，可在 Release 说明中提示，后续考虑代码签名。
4. **体积**：内嵌数据 + WebView 方案控制在 12 MB 以内。
5. **中文路径与编码**：Windows 下统一 UTF-8，导出 CSV 使用 UTF-8 BOM 以便 Excel 正确识别。

## 9. 待确认事项

- [ ] 技术栈：方案 A / B / C
- [ ] 数据分发：内置 / 外置 / SQLite
- [ ] 开源许可证：MIT / Apache-2.0 / GPL-3.0
- [ ] 导出格式：JSON / CSV / SQLite（可多选）
- [ ] 仓库是否直接包含完整数据集（涉及版权与体积）
