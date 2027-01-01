# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.1] - 2026-12-04

### Fixed

- Records left without a classification symbol during the PDF parse (145 in 2026.01, 113 in 2025.01,
  e.g. stray guide lines such as `犁`) are dropped from the datasets. Row counts are now 80,107
  (2026.01) and 79,801 (2025.01), and the result-list total matches the status bar again.

## [1.2.0] - 2027-01-01

### Added

- Historical IPC editions **2008.01, 2008.04, 2009.01, 2010.01, 2011.01, 2012.01, 2018.01, 2019.01,
  2020.01, 2021.01, 2022.01, 2023.01 and 2024.01** embedded as `ipc_<edition>.json.gz` next to the
  existing datasets, so the version drop-down now offers 15 editions (2008.01 – 2026.01). The tables
  were cleaned (index-fragment rows with duplicate symbols removed), converted with
  `scripts/export_history.py` and add about 20 MB to the single-file exe (~100 MB in total).
- IPC **2025.01** edition dataset (`src/IPCFind/Resources/data/ipc_2025.01.json.gz`, 79,801 rows
  across sections A–H), embedded next to the 2026.01 dataset and offered in the version drop-down.
  Selecting an edition scopes every search, the result list and the dot-group chain to that edition.

### Changed

- Project identities unified on **IPCFind**: `src/IPCFind/IPCFind.csproj`, `IPCFind.sln`, root
  namespace `IPCFind`, embedded resource names and the WebView2 user-data folder. Build commands,
  CI workflows and documentation follow the new paths.
- Repository data policy: only the gzipped datasets (`src/IPCFind/Resources/data/*.json.gz`, ~3.5 MB)
  are versioned; uncompressed `data/*.json` are build intermediates and stay git-ignored.
- Brand wordmark updated from the provisional "IPCLens" to **IPCFind** (`docs/logo.png`).

### Fixed

- Historical editions (2008.01–2019.01) data cleanup: 42 truncated `/0` symbols (e.g. `H01H35/0`)
  corrected to `/00` or merged into the existing `/00` entry with titles checked against the source
  PDFs; several hundred names broken by wrapped lines and parenthetical cross-references (empty
  names, bare `)`/`）`, or names starting with punctuation or `/`) restored from other editions,
  range-form rows given their printed “contained in …” note, and one mis-split `B10` entry fixed
  to `H04B10/25`.
- **2020.01** edition re-parsed from the source PDFs with the wrapped-symbol layout taken into
  account: subgroup digits that had wrapped to the next line (8,256 occurrences) are joined back to
  their symbol, and titles printed on the same line as the symbol are split correctly. Duplicate
  symbols drop from 2,256 groups to 0, no truncated/invalid symbols remain, and titles polluted
  by following entries are cleaned; the edition grows from 73,742 to 76,325 rows.
- **2022.01** section H re-parsed the same way: 145 duplicate groups from wrapped subgroup numbers
  (e.g. `H01L27/115` + `02` → `H01L27/11502`) are resolved and the dot-group level is taken from
  the printed dot column; section H grows from 8,822 to 10,025 rows and the edition from 77,133 to
  78,336 rows.
- CI referenced `IpcLookup.exe`, which the build no longer produces; both workflows now publish and
  attach `IPCFind.exe`.
- Switching editions with a cached dataset left the edition label and row count in the status bar
  showing the previous edition; both now follow the selected edition every time.
- Class/subclass headings whose symbol sits vertically centred next to their title (e.g. `A21D`)
  lost their title in the printed-layout parse and only kept a trailing `[2006.01]`; such entries
  are now recovered from the title block above the symbol, or cross-filled from the other edition.
- Titles that picked up a stray leading guide line (`犁` in front of `A01B3/00`), a duplicated
  segment, or a trailing "小类索引" block are normalised during export.
- Directory-page entries and empty-title fragments are dropped, so every remaining symbol carries a
  name.

## [1.0.1] - 2026-12-04

### Added

- Copy buttons on every list row: hover a symbol or a title to reveal a copy button; clicking
  copies either the classification symbol or the title text to the clipboard.
- Copy buttons on the dot-group chain too: hovering a node in the right pane reveals one button
  after the symbol and one at the end of its title, so the ancestors can be copied as well.
- Startup overlay and skeleton loading: while WebView2 boots the window shows the brand mark,
  "正在准备界面…" and shimmering placeholder bars, so the first paint is no longer a blank pane.
  The overlay hands over to the page once navigation completes.
- Incremental list rendering (300 rows per batch, the next batch loads when scrolling to the
  bottom), so browsing the full 80,134-row list stays smooth.
- A thin (8 px) scrollbar on the result list while the window itself stays scrollbar-free.

### Changed

- Project and product name is now **IPCFind** (window title, single-instance mutex,
  `%APPDATA%\IPCFind\window.json`, `%LOCALAPPDATA%\IPCFind` WebView2 data).
- The dot-group chip now reads "层级 N 点组" instead of "层级 N 点".
- The detail panel no longer shows a separate "小类" chip; the upper dot-group chain sits on the
  same row as the level chip so the hierarchy reads left to right.
- Larger "IPC" lettering in the app icon.
- Application/title-bar icon replaced: the old "blue tile with the letters IPC" is gone, and both the
  exe icon and the header now use the graphic mark (blue roundel with three ascending bars). The icon
  is packaged as a multi-size `.ico` (16/24/32/48/64/128/256) so it stays crisp in the title bar,
  taskbar and Alt+Tab.
- The header no longer repeats the product wordmark on the right; the name lives only in the window
  title, the header keeps the mark plus "国际专利分类号查询" and the edition.
- Dropped the "2026.01 版" label beside the header title; the edition is still selectable and visible
  in the drop-down and in the status bar.

### Fixed

- The startup pane no longer flashes white: the WebView2 background colour is set to the page
  background, and in-page skeleton rows cover the gap between first paint and the dataset arriving.
- Clicking a row in the result list no longer updated the detail pane; the row click handler was
  restored, so selecting a symbol or keyword match immediately rebuilds the upper dot-group chain.
- Clearing or replacing a query now resets the list scroll position instead of leaving it mid-list.

### Removed

- Window-level scrollbars; the layout now fills the window height and only the result list scrolls.

## [1.0.0] - 2026-12-04

### Added

- Offline Windows desktop lookup for the IPC 2026.01 classification (sections A–H, 80,281 entries).
- Search by classification symbol (`A01B1/02`, `A01B1`) or Chinese keyword, code matches ranked first.
- Upper dot-group chain panel: selecting an entry shows 0 点组 → current level, each with symbol and title.
- Bare headings (`A`, `A01`, `A01B`) are queryable and display as "组标题" when they carry no symbol.
- IPC edition drop-down that scopes search to one dataset version.
- Dataset embedded into the executable as gzip-compressed JSON; single-file, self-contained publish.
- Window size and position remembered in `%APPDATA%\IPCFind\window.json`.
- Keyboard support: `↑`/`↓`, `Esc`, `Ctrl+F`, `F3`.
- `scripts/export_dataset.py` to regenerate the JSON dataset from the source PostgreSQL table.
- GitHub Actions workflows for CI build and tag-triggered release.

[1.0.0]: https://github.com/liyangmvp/IPCFind/releases/tag/v1.0.0

[1.0.1]: https://github.com/liyangmvp/IPCFind/releases/tag/v1.0.1


