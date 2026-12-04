# Contributing

Thanks for taking the time to improve IPC Lookup.

## Development environment

- Windows 10/11 x64
- [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0)
- Microsoft Edge WebView2 Runtime (preinstalled on Windows 11 and current Windows 10)

## Build and run

```powershell
dotnet build src/IpcLookup/IpcLookup.csproj -c Release
dotnet run --project src/IpcLookup/IpcLookup.csproj
dotnet publish src/IpcLookup/IpcLookup.csproj -c Release -o dist
```

## Pull requests

1. Open an issue first for anything larger than a bug fix, so the approach can be agreed on.
2. Keep the change focused; one topic per pull request.
3. Match the existing style: file-scoped namespaces, `_camelCase` fields, nullable enabled, no external
   UI framework beyond WinForms + WebView2.
4. Front-end code lives in `src/IpcLookup/Resources/web/` and is plain HTML/CSS/JS — no build step, no
   npm dependencies.
5. Describe what you changed and how you verified it (screenshot or steps). CI must pass.

## Data changes

The dataset is generated, not hand-edited. If a record looks wrong, fix the exporter
(`scripts/export_dataset.py`) or the parsing pipeline, regenerate `data/ipc_2026.01.json` and the
gzipped copies under `src/IpcLookup/Resources/data/`, and include only the gz files in the pull
request (the uncompressed JSON is git-ignored).

Never commit credentials, local PostgreSQL dumps, or WIPO PDFs.

## Commit messages

Conventional Commits style is appreciated, e.g. `feat: show dot-group depth in the result list`,
`fix: keep headings out of the ancestor chain`.
