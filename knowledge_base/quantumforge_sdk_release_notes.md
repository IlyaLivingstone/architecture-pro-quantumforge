# QuantumForge SDK 3.2 — release notes

QuantumForge Software выпустила **Nexara SDK 3.2** для интеграции с Lumen Field API и Obsidian Spire telemetry.

## Новое в 3.2

- Поддержка **Drymark edge nodes** — деплой агентов на периферийных узлах без GPU.
- Улучшенный retriever для внутренней документации: chunk overlap 32 токена, совместим с FAISS IndexFlatIP.
- Экспорт метрик в Luminary Observability Stack (совместимо с политикой SOC 2).

## Миграция

Команда Platform Engineering рекомендует обновиться до 3.2 до конца квартала.
Breaking change: переименован модуль `quantumforge.rag.legacy` → `quantumforge.rag.pipeline`.

## Контакты

Вопросы по SDK — канал `#nexara-sdk` в корпоративном мессенджере или тикет в Jira (компонент QFS-DOC).
