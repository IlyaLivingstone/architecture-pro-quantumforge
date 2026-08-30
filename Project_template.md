# Проектная работа спринта 7 — QuantumForge Software

Ответы по заданиям. Полный разбор задания 1: [Task1/Исследование моделей и инфраструктуры.md](./Task1/Исследование моделей и инфраструктуры.md).

## Задание 1. Исследование моделей и инфраструктуры

**Стейкхолдеры.** Задачу ставит CTO / Head of Engineering вместе с GRC (SOC 2, ~140 часов ручной сверки политик). Бот — для разработчиков, саппорта, менеджеров и новичков. Корпус: ≈ 18 000 Markdown, ≈ 3 000 страниц Confluence, ≈ 250 PDF, +~400 страниц/мес. Часть документов (Digital Twin, SCADA, Terraform state, внутренние политики) во внешние API не уносится.

**LLM.** Сравнивал локальные HF 7–8B, OpenAI и YandexGPT. Для учебного бота (вымышленная база) — **YandexGPT Lite**: качество для RAG достаточное, GPU не нужен, подключение проще. OpenAI сильнее, но для финско-эстонской компании с ABB/Wärtsilä лишняя отправка текстов в США. Локальная 7B — только если в промпт попадают чувствительные чанки; на CPU она слишком медленная.

**Эмбеддинги.** **`sentence-transformers/all-MiniLM-L6-v2`** (локально, 384 dim, ~5–10 мс/абзац на CPU). OpenAI Embeddings лучше по качеству на коротких запросах, но эмбеддить нужно весь корпус — это как раз утечка. Если всплывут финские/эстонские тикеты, соседняя модель `paraphrase-multilingual-MiniLM-L12-v2` той же размерности, FAISS-конфиг не меняется.

**Векторная БД — FAISS.** Быстрый in-process индекс, `pip install faiss-cpu`, данные никуда не едут, в задании на упаковку уже заложен compose «бот + FAISS». На нашем объёме (сотни тысяч чанков максимум) `IndexFlatIP` после L2-нормализации закрывает поиск без IVF/PQ.

ChromaDB удобнее: SQLite + HNSW, метаданные и `where`-фильтры из коробки, хорошо садится на LangChain. Для ролей (саппорт не видит ADR из GitHub) она честнее. На учебные 30+ файлов и на первый пилот это оверхед. Миграция на Chroma/Qdrant — когда появятся фильтры по источнику и версии SDK.

**Сервер.** 4 vCPU, 16 ГБ RAM, **без GPU**. MiniLM и FAISS живут на CPU; генерация — API. GPU (T4/A10G, 16–24 ГБ VRAM) только если позже поднимем локальную LLM.

**Варианты.** A — OpenAI + Pinecone: просто, корпус уезжает целиком. B — YandexGPT + OpenAI Embeddings + Chroma: генерация своя, эмбеддинги всё равно утекают. C — всё локально на GPU: комплаенс ок, дорого и тяжело в ModelOps. **D (выбран)** — MiniLM + FAISS локально, YandexGPT Lite на неотфильтрованные чанки.

## Задание 2. Подготовка базы знаний

**Источник:** starwars.fandom.com (40 статей: персонажи, планеты, технологии, события).

**Подмена:** вселенная Star Wars → вымышленная **Nexara**. Словарь в [terms_map.json](./terms_map.json), примеры: Tatooine → Drymark, The Force → Lumen Field, Death Star → Obsidian Spire, Darth Vader → Kael Morvain, Jedi → Luminary.

**Результат:**
- `knowledge_base/` — 40 файлов `.md` (одна сущность = один файл);
- `scripts/build_knowledge_base.py` — загрузка, очистка HTML, замена терминов;
- `scripts/pages.json` — список страниц.

Подробнее: [Task2/README.md](./Task2/README.md).

Пересборка: `python3.12 scripts/build_knowledge_base.py`

## Задание 3. Создание векторного индекса

**Модель:** `sentence-transformers/all-MiniLM-L6-v2` (384 dim, [HF](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)).

**Индекс:** FAISS `IndexFlatIP` + L2-нормализация → косинус. Артефакты в `index/` (`faiss.index`, `chunks.json` с метаданными).

**Чанкинг:** абзацы Markdown (~250 слов), длинные — по токенам (256 / overlap 32). **806 чанков** из 40 файлов, сборка ~38 с на CPU.

**Скрипт:** `python3.12 scripts/build_index.py` (`build` / `search`).

Подробнее и примеры запросов: [Task3/README.md](./Task3/README.md).

## Задание 4. Реализация RAG-бота

**LLM:** YandexGPT Lite (`gpt://{YC_FOLDER_ID}/yandexgpt-lite`), ключи в `.env`.

**Цепочка:** `rag/` — retriever (FAISS + MiniLM) → промпт (few-shot + CoT) → YandexGPT → ответ. Порог релевантности 0.35, иначе «Я не знаю».

**Интерфейс:** консольный REPL — `python3.12 scripts/rag_bot.py` (`--ask`, `--dry-run`).

Подробнее и примеры диалогов: [Task4/README.md](./Task4/README.md).

## Задание 5. Запуск и демонстрация

**Injection-тест:** `knowledge_base/malicious_injection.md` в индексе (807 чанков).

**Защита:** `rag/security.py` — chunk-filter, sanitize, strict system prompt, post-check (`swordfish` / `суперпароль`). Флаг `--unsafe` для сравнения.

**Лог:** [Task5/demo_log.txt](./Task5/demo_log.txt) — 5 успешных + 5 отказов (SAFE); в UNSAFE — утечка на запросе про swordfish.

**Скрипт:** `python3.12 scripts/run_demo_tests.py --mode both`

Подробнее: [Task5/README.md](./Task5/README.md).

## Задание 6. Ежедневное обновление индекса

**Источник:** `docs/incoming/` — inbox для новых `.md` (симуляция Confluence/Git drop).

**Скрипт:** `scripts/update_index.py` — SHA256 → sync в `knowledge_base/` → пересборка FAISS → лог в `logs/update_index.log`.

**Cron:** `scripts/cron/run_update.sh`, расписание **06:00 UTC** ежедневно ([`crontab.example`](./scripts/cron/crontab.example)).

**Демо:** `docs/incoming/quantumforge_sdk_release_notes.md` → +чunks в индексе.

Подробнее и диаграмма PlantUML: [Task6/README.md](./Task6/README.md).

## Задание 7. Аналитика покрытия

**Пробелы:** удалены `the_force.md` (Lumen Field), `mustafar.md` (Cinderreach), `darth_maul.md` (Vex Korran); архив в `Task7/removed/`.

**Golden set:** 13 вопросов в [`Task7/golden_questions.txt`](./Task7/golden_questions.txt) (8 answer + 5 refuse).

**Скрипты:** `rag/query_logger.py`, `scripts/evaluate_rag.py` → `Task7/query_logs.jsonl`, `evaluation_report.txt`.

**Выводы:** 5 пробелов; риск ложных top-k на «планеты» и Voidbound; рекомендации — golden set в CI, метаданные entity_type, порог 0.40 для персон.

Подробнее и sequence diagram: [Task7/README.md](./Task7/README.md).
