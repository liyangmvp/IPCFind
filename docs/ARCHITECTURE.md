# Architecture

## Runtime shape

IPC Lookup 是一个 WinForms 窗口，里面只放一个 WebView2 控件；界面本身是普通的 HTML/CSS/JS，
与网页原型完全同构。选择这种结构的原因：

- 界面（列表、上点组链、版本下拉）用 DOM 写比 WinForms 控件堆叠更省事，也更容易保持“简约现代”；
- 数据（8 万条）在 WebView2 的 JS 引擎里检索是毫秒级，不需要额外索引；
- 打包仍是单个 exe，用户体验等同于原生程序。

```
IPCFind.exe
  ├─ Program.cs        入口：DPI 模式、单实例互斥、启动 MainForm
  ├─ MainForm.cs       窗口、WebView2 初始化、https://app.local 虚拟资源服务、窗口状态记忆
  ├─ DatasetStore.cs   从程序集清单资源读出 ipc_<version>.json.gz，解压成 JSON 字节
  └─ Resources/
     ├─ web/           index.html / style.css / app.js / app.ico（编译为 EmbeddedResource）
     └─ data/          ipc_2026.01.json.gz（编译为 EmbeddedResource）
```

## Virtual host

WebView2 不能直接 `file://` 加载嵌入式资源，因此界面通过拦截自定义域名提供：

| 请求 | 响应 |
|------|------|
| `https://app.local/index.html`、`style.css`、`app.js`、`app.ico` | 从 `IpcLookup.Resources.web.*` 资源流读取 |
| `https://app.local/versions` | `["2026.01", …]`，由 `DatasetStore.Versions` 扫描清单资源名得出 |
| `https://app.local/data/{version}` | 对应版本的 JSON 数据（已解压），404 表示未打包该版本 |

`MainForm` 用 `AddWebResourceRequestedFilter("https://app.local/*", All)` 注册拦截器，
`CoreWebView2Environment.CreateAsync` 把 WebView2 用户数据放在 `%LOCALAPPDATA%\IpcLookup\WebView2`，
避免污染系统临时目录。

## Data model

每条记录是三元组 `(ipc, point, name)`，`part` 只在导出文件顶层保留用于分区统计：

- `ipc` 形如 `A01B3/08`，也包含 `A`、`A01`、`A01B` 这类没有 `/` 的标题行；
- `point` 是纸版分类表里的点数（缩进深度），`""` 表示 0 点组；
- `name` 是中文名称，带 `[2006.01]` 版本标记；少数条目是“组标题”（如“犁”“耙”），无号码。

## Search

`app.js` 的 `match()`：

1. 空查询 → 返回全部有号码的记录（渲染上限 300 条），并默认选中演示项 `A01B3/08`；
2. 有查询 → 先在 `ipc` 上做大小写无关的子串匹配，再在 `name` 上匹配，两段结果拼接，
   保证“号码命中”始终排在“名称命中”之前。

## Upper dot-group chain

`ancestors(index)` 从当前位置向前扫描同一小类（`ipc` 前 4 位，如 `A01B`）的记录：

- 遇到其他小类立即停止（数据按分类号顺序排列，跨小类说明已经越界）；
- 跳过没有 `/` 的部/大类/小类标题，它们不属于点组链；
- 依 `point` 长度依次收集 `d-1, d-2, … 0` 层最近的一条，得到 `0 点组 → 本级` 的完整链条。

0 点组本身没有上级，面板只显示自身并提示“本级为 0 点组（大组）”。

## Publish strategy

`PublishSingleFile + SelfContained + ReadyToRun + EnableCompressionInSingleFile`，输出约 75 MB 的
`IPCFind.exe`。体积主要来自 .NET WindowsDesktop 自包含运行时（含 WPF 程序集，无法通过
`ReferencePath` 剔除，属 runtime pack 固有内容）。不采用 IL trimming：WinForms 不支持，
`NETSDK1175` 会直接阻止构建。

唯一外部依赖是 WebView2 运行时（Windows 11 及近期 Windows 10 自带）。缺失时 `MainForm` 会弹窗
提示安装地址后退出，不会无声失败。

## Known limits

- 只发布 win-x64 单目标；ARM64 需要另加 `RuntimeIdentifier`。
- 数据集随 exe 编译，新增版本需要重新出包（`Resources/data/` 放多个 gz 即可，下拉框自动列出）。
- 检索是线性扫描 + 子串匹配，未做倒排索引；8 万条下无感知，若扩展到多版本十几万条仍可接受。
