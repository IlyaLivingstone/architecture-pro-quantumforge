# architecture-pro-quantumforge

Проектная работа спринта 7 курса «Архитектура ПО: продвинутый уровень» — RAG-бот для QuantumForge Software.

**Python 3.12** — для FAISS/torch нужна эта версия. На macOS команда `python` часто указывает на 3.8; используйте `python3.12` или `.venv/bin/python`.

## Быстрый старт

```bash
cd architecture-pro-quantumforge
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3.12 scripts/build_index.py build
python3.12 scripts/rag_bot.py --dry-run --ask "Кто такой Kael Morvain?"
```

YandexGPT: скопируйте `.env.example` → `.env`, затем `python3.12 scripts/rag_bot.py`.

## Структура репозитория

| Директория / файл | Содержание |
| ----------------- | ---------- |
| [Project_template.md](./Project_template.md) | Сводка по заданиям (для сдачи) |
| [Task1/](./Task1/) | Исследование моделей и инфраструктуры |
| [Task2/](./Task2/) | Подготовка базы знаний |
| [Task3/](./Task3/) | Векторный индекс (FAISS) |
| [Task4/](./Task4/) | RAG-бот (Few-shot, CoT) |
| [Task5/](./Task5/) | Демо, injection-тест, лог ([`demo_log.txt`](./Task5/demo_log.txt) — снимок до Task 7) |
| [Task6/](./Task6/) | Cron, update_index, inbox |
| [Task7/](./Task7/) | Golden set, evaluate, покрытие |
| [knowledge_base/](./knowledge_base/) | 40 документов (Nexara) |
| [docs/incoming/](./docs/incoming/) | Inbox новых документов (Задание 6) |
| [index/](./index/) | FAISS-индекс и метаданные чанков (генерируется) |
| [rag/](./rag/) | Модули RAG-пайплайна |
| [scripts/build_index.py](./scripts/build_index.py) | Сборка индекса и тестовый поиск |
| [scripts/rag_bot.py](./scripts/rag_bot.py) | Консольный бот |
| [scripts/run_demo_tests.py](./scripts/run_demo_tests.py) | 10 тестов (Задание 5) |
| [scripts/update_index.py](./scripts/update_index.py) | Обновление KB и индекса (Задание 6) |
| [scripts/evaluate_rag.py](./scripts/evaluate_rag.py) | Оценка на golden set (Задание 7) |
| [terms_map.json](./terms_map.json) | Словарь замен терминов |
