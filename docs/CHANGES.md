# Перечень изменений (вариант № 22)

## Добавленные компоненты

| Файл | Назначение |
|------|------------|
| `flaskr/polls.py` | Логика модуля: проверка данных (`normalize_poll`), расчёт результатов (`calculate_results`), операции с БД (`get_poll`, `get_user_vote`, `save_poll`, `delete_poll`, `cast_vote`), классы ошибок. |
| `flaskr/poll_views.py` | Blueprint `polls`: `GET/POST /<post_id>/poll`, `POST /<post_id>/poll/delete`, `POST /<post_id>/vote`. |
| `flaskr/templates/blog/detail.html` | Страница публикации с формой голосования или результатами. |
| `flaskr/templates/polls/edit.html` | Форма вопроса и четырёх вариантов для автора. |
| `tests/test_polls.py` | 32 теста модуля (модульные и интеграционные). |
| `test-data/poll_cases.json` | Корректные, граничные и ошибочные наборы данных. |

## Изменённые компоненты исходного приложения

| Файл | Изменение |
|------|-----------|
| `flaskr/schema.sql` | Таблицы `poll`, `poll_option`, `poll_vote` (UNIQUE post_id и UNIQUE (poll_id, user_id)). |
| `flaskr/__init__.py` | Регистрация blueprint `poll_views.bp`. |
| `flaskr/blog.py` | Маршрут `detail`; в `index` LEFT JOIN с `poll`; в `delete` удаление опроса вместе с публикацией. |
| `flaskr/templates/blog/index.html` | Заголовок стал ссылкой на страницу публикации, метка «Опрос». |
| `flaskr/templates/blog/update.html` | Ссылка «Опрос к публикации». |
| `flaskr/static/style.css` | Стили блока опроса, полос результатов и метки. |
| `tests/data.sql` | Тестовый опрос к публикации 1. |

## Соответствие требованиям

Т1 — `poll.post_id UNIQUE`, `save_poll`; Т2 — `normalize_poll`; Т3 — `login_required`
и `get_post(check_author=True)`; Т4 — `cast_vote`; Т5 — UNIQUE (poll_id, user_id) и
обработка `IntegrityError`; Т6 — `calculate_results`, `detail.html`; Т7 — проверка
`total > 0` в `save_poll`/`delete_poll`; Т8 — 24 исходных теста проходят.

## Собственный вклад

Анализ исходного кода, проектирование схемы БД и интерфейсов модуля, реализация
`polls.py`, `poll_views.py` и шаблонов, интеграция с `blog.py`, разработка тестов и
тестовых данных, отладка, инспектирование (flake8) и документация.
