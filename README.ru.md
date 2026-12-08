# memory-kit — каркас памяти рабочей папки

**English version:** [README.md](README.md)

Репозиторий содержит **только структуру** памяти: папки, схему, шаблоны заметок и инструмент
поиска `mem`. Литература, книги, ГОСТы и заметки сюда не попадают — они живут в рабочей папке
и в git не уезжают.

## Что внутри

| Путь | Что |
|---|---|
| `skeleton\Библиотека\` | каркас библиотеки: карта, схема, шаблоны, пустые разделы |
| `skeleton\tools\` | `mem_index.py` и `mem-all.cmd` — сквозной поиск по `*.md` рабочей папки |
| `setup.ps1` | разворачивает каркас в выбранной папке |

## Как развернуть на новом компьютере

```powershell
git clone https://github.com/mrpatrickstar26/dsh-memory-kit.git
cd dsh-memory-kit
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Target "C:\Users\<вы>\Desktop\Project DSH Test"
```

Если папка `Библиотека` уже существует, скрипт остановится: перезапись — только с `-Force`.

## Что сделать после разворота

1. Obsidian → «Открыть папку как хранилище» → выбрать рабочую папку.
2. Настройки → Сторонние плагины → установить **MCP Server** (zhuwenq), порт `27123`, требуется авторизация.
3. В плагине задать `blacklist`: `_tmp/`, `node_modules/`, `__pycache__/`, `reports/`, `.memory/`.
4. В профиль DSH (`~/.dsh/profiles/desktop/cordis.patch.yml`) добавить MCP-сервер:

```yaml
- insert:
    - id: mcp-obsidian
      name: "@deepseek-ai/dsh-mcp-client"
      config:
        serverName: obsidian
        transport: streamable-http
        url: 'http://127.0.0.1:27123/mcp'
        headers:
          Authorization: 'Bearer <токен из data.json плагина>'
        toolCallTimeoutMs: 30000
        startupTimeoutMs: 20000
        failOnStartupError: false
        reconnect:
          enabled: true
          maxAttempts: 5
```

5. Перезапустить DSH, проверить инструмент `mcp__obsidian__describe_vault`.
6. Собрать индекс: `tools\mem-all.cmd build`.

## Правило обновления

Схема и шаблоны — копии тех, что лежат в рабочей библиотеке. Правя `Система\схема-памяти.md`
или шаблон, скопируйте изменение в `skeleton\` (или попросите агента «обнови каркас»).
`tools\mem_index.py` в каркасе — тот же файл, что в рабочей папке.

## Лицензия

MIT — см. [LICENSE](LICENSE).
