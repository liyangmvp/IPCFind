# IPCFind · 国际专利分类号查询

<p align="center"><img src="docs/logo.png" width="320" alt="IPCFind logo"></p>

Windows 桌面端、完全离线的 IPC 分类号检索工具。输入分类号或中文关键词，左侧列出匹配的分类号与名称；
点击任意一条，右侧自上而下列出它的 **0 点组 → 本级点组** 完整上点组链。

![界面](docs/screenshot.png)

## 特性

- **离线可用**：全部数据编译进 exe，不连网、不装数据库、不需要安装程序。
- **单文件**：下载 `IPCFind.exe` 双击即用，无需安装 .NET 运行时。
- **号码 / 关键词一起搜**：`A01B1/02`、`A01B1`、`犁`、`播种` 都可；号码命中排在名称命中前面。
- **上点组链**：点中 3 点组，右侧按 0 → 1 → 2 → 3 逐级展示上级；每级都带号码与名称。
- **版本切换**：顶部下拉框限定搜索版本（当前内置 2026.01 版）。
- **键盘操作**：`↑` `↓` 选项，`Esc` 清空，`Ctrl+F` 聚焦搜索框。
- **启动不空白**：界面起来之前先显示品牌图形与骨架动画，数据到位后无缝接上。
- **记住窗口位置和大小**（`%APPDATA%\IPCFind\window.json`）。

输入具体号码时，列表收敛到命中项，右侧同步给出上级链：

![搜索示例](docs/screenshot-search.png)

## 下载

到 [Releases](../../releases/latest) 下载 `IPCFind.exe`，双击运行。适用于 Windows 10/11 x64。

程序界面基于 WebView2，需要 Microsoft Edge WebView2 运行时（Windows 11 与近年的 Windows 10 已自带；
精简系统可从[官网](https://developer.microsoft.com/microsoft-edge/webview2/)装 Evergreen 运行时）。

## 从源码构建

需要 Windows + .NET 8 SDK：

```powershell
dotnet publish src/IpcLookup/IpcLookup.csproj -c Release -o dist
```

产物 `dist/IPCFind.exe` 为自包含单文件（约 75 MB，含运行时）。

## 数据格式

仓库内只有 gzip 版 `src/IpcLookup/Resources/data/ipc_2026.01.json.gz`（2025.01 同路径），收录 IPC 2026.01 版 A~H 全部八个部，共 **80,252 条**：

```json
{
  "schema": "ipc-lookup/1",
  "version": "2026.01",
  "count": 80252,
  "records": [
    { "part": "A", "ipc": "A01B3/08", "point": "...", "name": "摆杆步犁[2006.01]" }
  ]
}
```

- `ipc`：分类号，也包含 `A`、`A01`、`A01B` 这类仅分部/大类/小类的标题行；
- `point`：该条目在纸版分类表中的点数，也就是点组深度（空串 = 0 点组）；
- `name`：中文名称，保留 `[yyyy.01]` 版本标记。

未压缩的 `data/*.json` 属于构建中间产物，不随仓库发布，需要时自己生成（从解析入库后的 PostgreSQL 表 `ipc_202601`）：

```powershell
python scripts/export_dataset.py --dsn "host=127.0.0.1 port=5432 dbname=patent user=postgres password=***" --out data/ipc_2026.01.json
```

## 目录结构

```
ipc-lookup/
├─ src/IpcLookup/            # WinForms + WebView2 宿主
│  ├─ Program.cs             # 入口、单实例互斥
│  ├─ MainForm.cs            # 窗口与 https://app.local 虚拟资源服务
│  ├─ DatasetStore.cs        # 读取内嵌 gz 数据集
│  └─ Resources/web/         # index.html / style.css / app.js / app.ico
├─ data/                     # 本地构建产物（已被 .gitignore 忽略）
├─ scripts/export_dataset.py # PostgreSQL → JSON
├─ docs/                     # 规划、架构、截图
└─ .github/workflows/        # CI 构建与发版
```

## 数据来源与版权

国际专利分类表由 **WIPO** 维护，中文名称取自 2026.01 版官方译本。分类内容版权归权利人所有；
本仓库附带数据仅为让检索工具开箱即用，供个人与内部检索使用。若权利人提出异议，将移除内置数据，
改为由程序读取外部数据文件。程序代码采用 MIT 许可证。

## 许可证

[MIT](LICENSE)
