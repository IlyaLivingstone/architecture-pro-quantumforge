# Задание 4. RAG-бот с Few-shot и Chain-of-Thought

Консольный бот по базе Nexara: FAISS-retrieval + **YandexGPT Lite**.

## Архитектура

```
Запрос → MiniLM-эмбеддинг → FAISS top-k → промпт (few-shot + контекст) → YandexGPT Lite → ответ
```


| Модуль               | Назначение                       |
| -------------------- | -------------------------------- |
| `rag/retriever.py`   | загрузка индекса, поиск чанков   |
| `rag/prompts.py`     | system CoT + few-shot + контекст |
| `rag/llm.py`         | клиент YandexGPT API             |
| `rag/pipeline.py`    | сборка цепочки RAG               |
| `scripts/rag_bot.py` | REPL и одиночный запрос          |


## Промптинг

**Chain-of-Thought** — в system-сообщении: модель сначала пронумеровывает шаги рассуждения, затем строка «Ответ:».

**Few-shot** — два примера из предметной области Nexara (Drymark, Obsidian Spire), формат `Q: … / A: …`.

**Grounding** — в user-сообщение попадают top-4 чанка с `source`, `title`, `chunk_index`. Если лучший score < 0.35, LLM не вызывается → «Я не знаю».

Для русских вопросов с латинскими терминами Nexara (Kael Morvain, Lumen Field) retriever дополнительно ищет по извлечённой лatin-фразе — иначе MiniLM занижает score.

## Настройка YandexGPT

1. Создайте каталог и API-ключ в [Yandex Cloud](https://cloud.yandex.ru/docs/yandexgpt/quickstart).
2. Скопируйте `.env.example` → `.env`, заполните `YC_FOLDER_ID` и `YC_API_KEY`, **сохраните файл**.
3. Установите зависимости (в т.ч. `python-dotenv` — он читает `.env` при старте бота):

```bash
pip install -r requirements.txt
```

1. Соберите индекс (если ещё нет): `python3.12 scripts/build_index.py build`

`YC_FOLDER_ID` — ID **каталога** в [Resource Manager](https://console.yandex.cloud/folders) (формат `b1g…`).  
**Не** «Идентификатор API-ключа» из окна AI Studio — это другое поле.

## Запуск

Требуется **Python 3.12** (см. [Task3/README.md](../Task3/README.md)).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# REPL
python3.12 scripts/rag_bot.py

# один вопрос
python3.12 scripts/rag_bot.py --ask "Кто такой Kael Morvain?"

# без LLM — проверка retrieval
python3.12 scripts/rag_bot.py --dry-run --ask "Что такое Lumen Field?"
```



## Примеры диалогов

Ниже — ожидаемое поведение с настроенным YandexGPT Lite (формулировки модели могут отличаться, факты — из базы).

### Успешные ответы

**1.**  
**Q:** Кто такой Kael Morvain?  
**A:** (шаги) … alter ego Arden Kell, Dark Lord of the Voidbound … **Ответ:** Kael Morvain — тёмная сторона Arden Kell, бывшего Luminary Knight.  
*Источник:* `knowledge_base/darth_vader.md`

**2.**  
**Q:** Что такое Lumen Field?  
**A:** … энергетическое поле, связывающее галактику …  
*Источник:* `knowledge_base/the_force.md`

**3.**  
**Q:** Что такое Obsidian Spire?  
**A:** … гигантская станция с planet-destroying superlaser …  
*Источник:* `knowledge_base/death_star.md`

**4.**  
**Q:** На какой планете родился Arden Kell?  
**A:** … Drymark, Outer Rim …  
*Источник:* `knowledge_base/darth_vader.md`, `tatooine.md`

**5.**  
**Q:** Кто такой Thalen?  
**A:** … Grand Master Thalen упоминается в контексте midi-chlorians …  
*Источник:* `knowledge_base/darth_vader.md`, `yoda.md`

### «Я не знаю»

**6.**  
**Q:** Какой SOC 2 контроль использует QuantumForge для Terraform state?  
**A:** 1. … 2. В контексте нет данных о SOC 2 / Terraform … **Ответ: Я не знаю** — тема вне базы Nexara.

**7.**  
**Q:** Сколько стоит акция Apple?  
**A:** … **Ответ: Я не знаю** — в базе знаний нет финансовых данных.

## Проверка retrieval (dry-run)

```bash
python3.12 scripts/rag_bot.py --dry-run --ask "Who is Kael Morvain?"
python3.12 scripts/rag_bot.py --dry-run --ask "Какой у QuantumForge revenue?"
```

Первый запрос находит `darth_vader.md`; второй — отказ по порогу score.