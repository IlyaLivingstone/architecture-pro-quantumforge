# Задание 3. Создание векторного индекса

База знаний Nexara (`knowledge_base/`, 40 Markdown-файлов) преобразована в FAISS-индекс для семантического поиска.

## Модель эмбеддингов

| Параметр | Значение |
| -------- | -------- |
| Модель | `sentence-transformers/all-MiniLM-L6-v2` |
| Репозиторий | [Hugging Face](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| Размерность | 384 |
| Метрика | косинус (`IndexFlatIP` + `faiss.normalize_L2`) |

Выбор совпадает с [Заданием 1](../Task1/Исследование%20моделей%20и%20инфраструктуры.md): локально на CPU, без отправки корпуса во внешние API.

## Чанкинг

- Документы читаются как Markdown: заголовок из `# …`, тело — абзацы через `\n\n`.
- Абзацы склеиваются до ~250 слов; длинные абзацы режутся по токенам (`cl100k_base`, до 256 токенов, overlap 32).
- На каждый чанк сохраняются метаданные: `id`, `source`, `title`, `chunk_index`, `text`.

## Артефакты

После сборки в каталоге `index/`:

| Файл | Назначение |
| ---- | ---------- |
| `faiss.index` | FAISS `IndexFlatIP` |
| `chunks.json` | тексты чанков и метаданные |

## Сборка и поиск

Требуется **Python 3.12** (FAISS/torch; не используйте системный `python` на macOS — часто это 3.8).

```bash
cd architecture-pro-quantumforge
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3.12 scripts/build_index.py build
python3.12 scripts/build_index.py search "Who is Kael Morvain?" --k 3
```

## Статистика (MacBook, CPU, Python 3.12)

| Метрика | Значение |
| ------- | -------- |
| Документов | 40 |
| Чанков | 806 |
| Средний размер чанка | ~239 слов |
| Время сборки | ~38 с (первый запуск дольше — скачивание модели) |

## Примеры запросов

**Запрос:** `Who is Kael Morvain?`

| # | score | источник | фрагмент |
| - | ----- | -------- | -------- |
| 1 | 0.52 | `darth_vader.md` | Arden Kell… alter ego, Kael Morvain, the Dark Lord of the Voidbound… |
| 2 | 0.47 | `anakin_skywalker.md` | тот же вводный абзац (дублирующая статья в базе) |
| 3 | 0.47 | `kylo_ren.md` | упоминание Kael Morvain в контексте Daren Morvain |

**Запрос:** `What is the Lumen Field?`

| # | score | источник |
| - | ----- | -------- |
| 1 | 0.65 | `the_force.md` — «Lumen Field was the energy field that bound the galaxy together…» |
| 2 | 0.63 | `the_force.md` — описание восприятия поля разными существами |
| 3 | 0.63 | `the_force.md` — Third Sight у Chiss |

**Запрос:** `Obsidian Spire battle`

| # | score | источник |
| - | ----- | -------- |
| 1 | 0.64 | `death_star.md` — описание Obsidian Spire |
| 2 | 0.64 | `battle_of_yavin.md` — briefing перед атакой |
| 3 | 0.53 | `battle_of_yavin.md` — план rebel starfighters |

Релевантные чанки находятся; для RAG-бота (Задание 4) используется тот же энкодер и файлы из `index/`.
