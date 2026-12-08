# dsh-memory-kit

Skeleton of a file-based memory system for **DeepSeek Harness (DSH)**: an Obsidian vault used as a
library of project cards, topic literature and a journal, plus a small FTS5 search tool.

**Structure only.** No notes, books, standards or personal data — those live in your working folder
and never enter this repository.

## What's inside

| Path | Purpose |
|---|---|
| `skeleton/Библиотека/` | vault skeleton: map, schema, note templates, empty sections |
| `skeleton/tools/` | `mem_index.py` + `mem-all.cmd` — full-text search across `*.md` |
| `setup.ps1` | deploys the skeleton into a target folder |

Folder names inside the skeleton are Russian (`Библиотека` = library, `Проекты` = projects,
`Темы` = topics, `Журнал` = journal, `Система` = system) because the vault is used in Russian.
Rename them if you prefer — nothing in the code depends on those names.

## Requirements

- Windows with PowerShell 5.1+ (the setup script is Windows-only)
- Python 3.9+ available as `py -3`
- Obsidian (desktop)
- Optional: **MCP Server** plugin for Obsidian (zhuwenq) — lets an agent read and write the vault over MCP

## Install

```powershell
git clone https://github.com/mrpatrickstar26/dsh-memory-kit.git
cd dsh-memory-kit
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Target "C:\path\to\working-folder"
```

An existing `Библиотека` folder is never overwritten unless `-Force` is passed.

## After setup

1. Obsidian → **Open folder as vault** → pick the working folder.
2. Settings → Community plugins → install **MCP Server** (zhuwenq). Default port `27123`, auth required.
   The token lives in `.obsidian/plugins/mcp-server/data.json`.
3. In the plugin settings set `blacklist` to `_tmp/`, `node_modules/`, `__pycache__/`, `reports/`, `.memory/`.
4. Add an MCP server to the DSH profile (`~/.dsh/profiles/desktop/cordis.patch.yml`):

```yaml
- insert:
    - id: mcp-obsidian
      name: "@deepseek-ai/dsh-mcp-client"
      config:
        serverName: obsidian
        transport: streamable-http
        url: 'http://127.0.0.1:27123/mcp'
        headers:
          Authorization: 'Bearer <token from data.json>'
        toolCallTimeoutMs: 30000
        startupTimeoutMs: 20000
        failOnStartupError: false
        reconnect:
          enabled: true
          maxAttempts: 5
```

5. Restart DSH and check the `mcp__obsidian__describe_vault` tool.
6. Build the search index: `tools\mem-all.cmd build`.

## Search tool

```
py -3 tools/mem_index.py build | update | status
py -3 tools/mem_index.py search "query" [--project NAME] [--topic NAME] [--corpus vault|repo|root]
                                       [--limit 8] [--json]
```

It indexes every `*.md` under the working folder and skips `_tmp`, `.memory`, `node_modules`, `.git`,
`.obsidian` and `memory-kit`. The database is `.memory/workspace.db`; `search` and `status` open it
read-only when the folder is not writable.

Output format: `path:line [section] (project | topic | corpus)`.

## Note schema

See `skeleton/Библиотека/Система/schema.md` (Russian). Frontmatter fields:
`type` (`project`, `decision`, `research`, `literature`, `note`, `journal`, `index`), `date`, `status`,
`project`, `topic`, `source`, `tags`.

## Keeping the kit in sync

`schema.md` and the templates are copies of the ones in the working library. After editing them there,
copy the change back into `skeleton/` (or ask your agent to "refresh the kit"). On deploy `setup.ps1`
renames `schema.md` to `схема-памяти.md`, so the vault never holds two notes with the same name.

## Русская версия

[README.ru.md](README.ru.md)

## License

MIT — see [LICENSE](LICENSE).
