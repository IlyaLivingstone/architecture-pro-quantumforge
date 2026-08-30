# Задание 6. Ежедневное обновление индекса

Автоматизация актуализации базы знаний Nexara: новые документы → чанки → эмбеддинги → FAISS.

## Источник данных

| Параметр | Значение |
| -------- | -------- |
| Каталог | [`docs/incoming/`](../docs/incoming/) |
| Формат | Markdown (`.md`) |
| Подхват | SHA256-сравнение с [`index/manifest.json`](../index/manifest.json) (генерируется) |

**Как появляются файлы:** симулируем корпоративный inbox — экспорт из Confluence, drop из Git CI или ручное копирование в `docs/incoming/`. Скрипт находит **новые** и **изменённые** файлы (по хешу), копирует в `knowledge_base/` и пересобирает индекс. Базовые 41 статья Nexara остаются в `knowledge_base/`; inbox только для дополнений.

## Скрипт обновления

[`scripts/update_index.py`](../scripts/update_index.py):

1. Сканирует `docs/incoming/*.md`
2. Сравнивает SHA256 с manifest
3. Копирует новые/изменённые в `knowledge_base/`
4. Вызывает `build_index.cmd_build` (чанкинг + MiniLM + FAISS)
5. Пишет лог (stdout + append в файл)

```bash
python3.12 scripts/update_index.py
python3.12 scripts/update_index.py --force-rebuild   # полная пересборка
python3.12 scripts/update_index.py --remove-missing  # удалить из KB исчезнувшие из inbox
```

## Периодический запуск (cron)

| Параметр | Значение |
| -------- | -------- |
| Расписание | **каждый день в 06:00 UTC** (09:00 MSK) |
| Обёртка | [`scripts/cron/run_update.sh`](../scripts/cron/run_update.sh) |
| Пример crontab | [`scripts/cron/crontab.example`](../scripts/cron/crontab.example) |

```bash
chmod +x scripts/cron/run_update.sh
crontab -e
# вставить строку из crontab.example (путь к проекту заменить)
```

**При ошибке:** exit code 1 → cron может отправить mail пользователю; детали в `logs/update_index.log`. Повтор — на следующий день или вручную: `bash scripts/cron/run_update.sh`.

## Логирование

Файл: [`logs/update_index.log`](../logs/update_index.log) (append).  
Пример успешного прогона: [`update_log.txt`](./update_log.txt).

Поля лога:
- время старта/завершения и длительность
- scanned / added / updated / unchanged / removed
- chunks до → после, размер `faiss.index`
- ошибки (если были)

## Архитектурная диаграмма

C4 Container (как в спринте 1): [`architecture.puml`](./architecture.puml)

```bash
# просмотр (если установлен plantuml / VS Code PlantUML):
plantuml Task6/architecture.puml
```

## Демо: добавление документа

1. Положите файл в inbox (уже есть [`quantumforge_sdk_release_notes.md`](../docs/incoming/quantumforge_sdk_release_notes.md))
2. Запустите обновление:

```bash
python3.12 scripts/update_index.py
```

3. Проверьте поиск:

```bash
python3.12 scripts/build_index.py search "Nexara SDK 3.2"
python3.12 scripts/rag_bot.py --dry-run --ask "Что нового в SDK 3.2?"
```

Ожидание: в индексе +N чанков, retrieval находит release notes.

## Выводы

- **Incremental sync по хешу** — не перекачиваем неизменённые файлы; индекс пересобирается только при изменениях (для ~800 чанков ~40 с на CPU приемлемо).
- **Manifest** в `index/` — состояние синхронизации; в git не коммитится (как и сам индекс).
- **Cron + shell-обёртка** — venv, единый лог, код возврата для мониторинга.
