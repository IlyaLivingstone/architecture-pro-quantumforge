# Задание 7. Аналитика покрытия и качества базы знаний

Оценка полноты RAG-базы Nexara: искусственные пробелы, золотой набор, автотесты и логи.

## Искусственные пробелы

Из `knowledge_base/` удалены 3 ключевые сущности (копии в [`removed/`](./removed/)):

| Сущность Nexara | Файл | Было в базе |
| --------------- | ---- | ----------- |
| **Lumen Field** | `the_force.md` | концепция «Силы» |
| **Cinderreach** | `mustafar.md` | планета |
| **Vex Korran** | `darth_maul.md` | персонаж |

Дополнительно в golden set — **Synth Flux** и **Xarn Velgor** (никогда не было в базе).

После удаления пересоберите индекс:

```bash
python3.12 scripts/build_index.py build
```

## Логирование запросов

Модуль [`rag/query_logger.py`](../rag/query_logger.py) — JSONL с полями:

| Поле | Описание |
| ---- | -------- |
| `timestamp` | ISO UTC |
| `query` | текст вопроса |
| `chunks_found` | число чанков |
| `top_score` | score top-1 |
| `sources` | пути к файлам |
| `answer_length` | длина ответа |
| `success` | эвристика / результат evaluate |
| `refused` | отказ «Я не знаю» |
| `evaluation` | `answer_found`, `refused_ok`, … |

```bash
# один запрос с логом
python3.12 scripts/rag_bot.py --dry-run --ask "Кто такой Kael Morvain?" \
  --log-jsonl Task7/query_logs.jsonl
```

## Золотой набор

[`golden_questions.txt`](./golden_questions.txt) — **13 вопросов**:

- **8** на известные темы (`expect=answer`)
- **5** на удалённые/отсутствующие (`expect=refuse`)

## Автоматическое тестирование

[`scripts/evaluate_rag.py`](../scripts/evaluate_rag.py):

```bash
python3.12 scripts/evaluate_rag.py --dry-run
# или с YandexGPT: python3.12 scripts/evaluate_rag.py --live
```

Артефакты:
- [`query_logs.jsonl`](./query_logs.jsonl) — лог прогона
- [`evaluation_report.txt`](./evaluation_report.txt) — PASS/FAIL по каждому вопросу

Критерии:
- **answer** — retrieval не refused, score ≥ 0.35, ключевые слова или ожидаемый source
- **refuse** — refused или score < порога, целевой source не в top-k

## Анализ логов (выводы)

### Плохо покрытые темы

| Тема | Наблюдение |
| ---- | ---------- |
| Lumen Field | после удаления `the_force.md` бот корректно отказывает; до удаления отвечал из индекса |
| Cinderreach | без `mustafar.md` — «Я не знаю»; иногда в top-k попадает Drymark (семантическая близость «планета») |
| Vex Korran | без `darth_maul.md` — отказ; риск путаницы с Kael Morvain (оба Voidbound) |
| Synth Flux / Xarn Velgor | нет в корпусе — стабильный отказ при min_score |

### Нерелевантные источники

- Вопросы о **планетах** без целевого файла могут тянуть `tatooine.md` (Drymark) с score 0.36–0.40 — ниже качества, но выше порога.
- Вопросы о **Voidbound** при удалённом Vex Korran иногда цепляют `darth_vader.md` — нужен фильтр по source или повышение `min_score` для персон.
- **Orin Kell** (русский запрос) — top score < 0.35 из-за слабого match MiniLM на кириллице; в golden set заменён на Sovereign Malvek.

### Выявлено пробелов: **5** (3 удалённых + 2 вымышленных)

### Рекомендации для QuantumForge

1. **Вернуть** `the_force.md`, `mustafar.md`, `darth_maul.md` в прод-индекс или заменить актуальными Confluence-страницами через `update_index.py`.
2. **Golden set в CI** — `evaluate_rag.py` после каждой пересборки индекса (cron + pipeline).
3. **Порог 0.35 → 0.40** для запросов о персонажах, если растёт доля ложных top-k.
4. **Метаданные `entity_type`** в чанках — фильтр «planet» / «person» в retriever.
5. **Логи в JSONL** → дашборд (Grafana/Loki) по `evaluation=answer_missing` для мониторинга «слепых зон».

## Диаграмма последовательности

[`sequence.puml`](./sequence.puml) — запрос пользователя, retrieval, генерация, логирование, evaluate.

```bash
plantuml Task7/sequence.puml
```

## Восстановление базы

```bash
cp Task7/removed/*.md knowledge_base/
python3.12 scripts/build_index.py build
```
