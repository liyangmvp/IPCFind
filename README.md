# IPCFind · IPC classification lookup

<p align="center"><img src="docs/banner.png" width="100%" alt="IPCFind banner"></p>

<p align="center"><img src="docs/logo.png" width="320" alt="IPCFind logo"></p>

A Windows desktop, fully **offline** lookup tool for the **International Patent Classification (IPC)**.
Type a classification symbol or a Chinese keyword, and the right pane lists the full
**0 点组 → current dot-group** ancestor chain of the selected entry.

[![build](https://github.com/liyangmvp/IPCFind/actions/workflows/build.yml/badge.svg)](../../actions/workflows/build.yml)
[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

![screenshot](docs/screenshot.png)

中文说明见 [README.zh-CN.md](README.zh-CN.md)。

## Features

- **Offline first** — the whole dataset is embedded in the executable; no network, no database, no installer.
- **Single-file exe** — download and double-click. Nothing else to install.
- **Search by code or keyword** — `A01B1/02`, `A01B1`, `犁`, `播种` all work; code matches rank before name matches.
- **Upper dot-group chain** — every result shows its ancestors (0 点组 → 1 点组 → … → current).
- **Version switch** — the version drop-down scopes the search to a specific IPC edition (2025.01 and
  2026.01 shipped).
- **Keyboard friendly** — `↑`/`↓` to move, `Esc` to clear, `Ctrl+F` to focus the search box, `F3` too.

Type a concrete symbol and the list narrows to the hits while the chain stays in sync:

![search example](docs/screenshot-search.png)

## Download

Grab `IPCFind.exe` from the [latest release](../../releases/latest) and double-click it.
Windows 10/11 x64. The Microsoft Edge WebView2 Runtime is required — it ships with Windows 11 and
with current Windows 10 builds; on trimmed systems install the
[Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).

## Build from source

Requires the .NET 8 SDK on Windows.

```powershell
dotnet publish src/IPCFind/IPCFind.csproj -c Release -o dist
```

The output `dist/IPCFind.exe` is a self-contained single file (~75 MB, runtime included).

## Data

| edition | file (in the repo)                                | rows    |
|---------|---------------------------------------------------|---------|
| 2026.01 | `src/IPCFind/Resources/data/ipc_2026.01.json.gz` | 80,107  |
| 2025.01 | `src/IPCFind/Resources/data/ipc_2025.01.json.gz` | 79,801  |

Each dataset holds all eight IPC sections (A–H). Example record (uncompressed for readability):

```json
{
  "schema": "ipc-lookup/1",
  "version": "2026.01",
  "source": "IPC 2026.01 (WIPO)",
  "count": 80107,
  "records": [
    { "part": "A", "ipc": "A01B3/08", "point": "...", "name": "摆杆步犁[2006.01]" }
  ]
}
```

| field   | meaning |
|---------|---------|
| `part`  | IPC section letter, `A`–`H` |
| `ipc`   | classification symbol; also carries bare headings such as `A`, `A01`, `A01B` |
| `point` | dot count of the entry in the printed scheme — this is the dot-group depth (`""` = 0 点组) |
| `name`  | Chinese title, keeping the `[yyyy.01]` revision tag |

Only the gzipped files are versioned: they are the payload embedded into the exe. The uncompressed
`data/*.json` files are build intermediates, kept out of the repository and regenerated on demand:

```powershell
python scripts/export_dataset.py --dsn "host=127.0.0.1 port=5432 dbname=patent user=postgres password=..." --out data/ipc_2026.01.json
```

## Repository layout

```
ipc-lookup/
├─ src/IPCFind/            # WinForms + WebView2 host
│  ├─ Program.cs             # entry point, single-instance guard
│  ├─ MainForm.cs            # window, virtual https://app.local host
│  ├─ DatasetStore.cs        # reads embedded gz datasets
│  └─ Resources/
│     ├─ web/                # index.html, style.css, app.js, app.ico
│     └─ data/*.json.gz      # embedded datasets (one per IPC edition)
├─ data/                     # local build output (git-ignored), see "Data" above
├─ scripts/
│  ├─ ipcparse2.py           # PDF column detection / line joining helpers
│  ├─ ipcparse5.py           # v5 parsing kernel (name ownership rules)
│  ├─ ipcparse2025.py        # 2025.01 entry point and layout parameters
│  ├─ build_dataset.py       # records → ipc_<edition>.json(.gz), optional CSV
│  └─ export_dataset.py      # PostgreSQL → JSON exporter
├─ docs/                     # PLAN.md, ARCHITECTURE.md, screenshot
└─ .github/workflows/        # CI build and release
```

## Data source and copyright

The International Patent Classification is maintained by **WIPO**. The Chinese titles come from the
official CNIPA translation of the 2026.01 edition. All classification content remains the property of
its rights holders; this repository ships the dataset only to make the lookup tool self-contained for
personal and internal search use. If a rights holder objects, the dataset will be removed and the tool
will load an external data file instead. The code itself is MIT licensed.

## License

[MIT](LICENSE)

