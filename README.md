# Engineering Harness

Публичный журнал и набор постепенно проверяемых инженерных практик для разработки с AI-агентами.

## Статус

Это пилот, а не готовая Software Factory. Рабочий процесс ведётся вручную: напрямую в IDE или через штатную Orca Orchestration, когда делегирование оправдано. Добавлен экспериментальный опциональный локальный runtime: preflight, gate, проверка формы handoff и task packet, журнал этапов, пример Git hook и CI-тесты. Автоматического запуска агентов нет. Наблюдения из одного проекта считаются гипотезами, пока не подтверждены новыми задачами.

## Принципы текущего пилота

- Сначала сохранить полную спецификацию как источник истины, затем сверить её с кодом и разложить на небольшие задачи.
- Task Packet для Worker содержит только текущую цель, нужный контекст, ограничения, разрешённые файлы и критерии приёмки.
- Использовать Workers и Tasks установленной версии Orca; перед новыми командами читать соответствующий официальный skill. Не додумывать возможности CLI.
- Назначать одного владельца общему контракту и не допускать одновременного редактирования одних файлов.
- Считать handoff доставленным только после подтверждения получения. Если обмен между Runs не сработал, передать сообщение через координатора.
- Проверять фактический diff и актуальные результаты команд. Отчёт Worker сам по себе не подтверждает качество реализации.
- Подбирать проверки по размеру задачи: локальные — после небольшого изменения, интеграционные — после функционального среза, полный набор — в согласованном Verification.
- Для серии связанных визуальных блоков планировать один точечный браузерный проход, если отдельная проверка каждого блока не нужна для диагностики.
- Не запускать тесты, менять зависимости, создавать коммиты, публиковать или выполнять необратимые действия без разрешения, предусмотренного конкретной задачей.
- Выбирать модель по сложности, риску и доступному бюджету; не закреплять модель за ролью. По умолчанию работать напрямую, делегировать только при обоснованной пользе (см. workflows/lifecycle.md).

## Границы публикации

В этот репозиторий попадают только проверенные и обезличенные инженерные практики. Не публикуются секреты, токены, пароли, персональные или клиентские данные, приватные спецификации, необработанные логи и handoff-сообщения, локальные пути, содержимое `.env`, скриншоты и артефакты без отдельной проверки. Правила конкретного проекта остаются источником истины для его кода и не заменяются этим репозиторием.

Публичная видимость репозитория не означает разрешение на повторное использование: лицензию ещё предстоит выбрать.

## Документы

- [`docs/context.md`](docs/context.md) — текущее состояние пилота, подтверждённые предпочтения и наблюдения.
- [`docs/decision-log.md`](docs/decision-log.md) — решения и гипотезы; новые записи добавляются сверху.

## Следующий шаг

Продолжить пилот на реальных задачах, фиксировать только значимые решения и фактические результаты, а автоматизацию проектировать после ретроспективы по нескольким прогонам.

## Подключение к существующей команде

Командные правила, Skills, агенты и исполняемые проверки имеют приоритет. Не устанавливайте второй полный Harness: используйте компактный профиль проекта, необходимые модули и локальные записи решений. Оркестрация опциональна. Уточнения проверок и разрешений — часть ручного пилота; исполняемые механизмы доступны как opt-in пилот, а не обязательная надстройка. См. [настройку](docs/setup.md), [проверки](rules/verification.md) и [жизненный цикл](workflows/lifecycle.md).

## Runtime v0.2 (эксперимент)

Python 3.10+ и Git, без внешних Python-зависимостей. Запуск и конфигурация описаны в [docs/runtime.md](docs/runtime.md). Команды не подключают агента автоматически и не меняют Git. Тесты: `python -m unittest discover -s tests -v`.

## Engineering practice extensions (2026-12-08 pilot)
The lifecycle now includes progressive context loading, fresh-context checkpoints, product discovery, requirement traceability, evidence-based completion, project-native architecture fitness checks, independent evaluation, observability and controlled Harness experiments/cleanup. Every visual UI packet includes the [UI quality pass](rules/frontend.md) with modern-css when available and actual browser evidence. See [evaluation workflow](workflows/harness-evals.md) and [evidence template](templates/evidence.md). These are agent-facing policy changes, not claims of new executable runtime features. Pilot and measure before broader adoption.

Backend and fullstack changes now use the [Backend Quality Pass](rules/backend.md), complementing the UI quality pass. Both are agent-facing policy; executable checks use project-native tooling.

## Improvement Engine (pilot)
Optional local executable retrospective analytics: structured observations, recurring patterns, proposal seeds and paired evaluation. Agent-driven experiments and reviewed PRs; no autonomous updates. See [Improvement Engine](docs/improvement.md).
