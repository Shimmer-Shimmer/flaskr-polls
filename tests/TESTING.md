# Тестирование модуля опросов

## Порядок выполнения

```bash
pip install -e ".[test]" pytest-cov
pytest -v                      # все 58 тестов
pytest -v tests/test_polls.py  # только модуль опросов (34 теста)
pytest --cov=flaskr            # покрытие
```

Каждый тест получает новую временную базу SQLite (фикстура `app` в
`conftest.py`), заполненную из `tests/data.sql`: пользователи test/test (автор
публикации 1) и other/other, опрос «Which language?» с вариантами Python (id 1),
Java (id 2), C# (id 3) без голосов. Наборы для проверки формы берутся из
`test-data/poll_cases.json`.

## Сценарии

| № | Сценарий | Ожидаемый результат | Тест |
|---|----------|--------------------|------|
| П1 | Корректные данные (2 и 4 варианта, пробелы, пропуск поля) | Пробелы обрезаны, пустые поля отброшены | test_normalize_valid |
| П2 | Вариант ровно 100 символов | Принимается (граница) | test_normalize_valid[option-exactly-100-chars] |
| П3 | Пустой вопрос, 1 или 5 вариантов, дубли, 101 и 201 символ | PollValidationError с пояснением | test_normalize_invalid |
| П4 | Расчёт 2/0/1 голосов и опрос без голосов | 66.7 / 0.0 / 33.3 %, без деления на ноль | test_calculate_results* |
| П5 | Автор создаёт опрос через форму | Опрос сохранён, переход на /2 | test_create_poll |
| П6 | Не автор открывает форму опроса | 403 | test_only_author_edits_poll |
| П7 | Гость отправляет форму или голос | Перенаправление на /auth/login | test_poll_login_required |
| П8 | Голосование и вывод результатов | «Ваш голос учтён.», «Всего голосов: 1» | test_vote_and_results |
| П9 | Повторный голос | «Вы уже проголосовали…», счётчик 1 | test_repeat_vote_rejected |
| П10 | Чужой option_id / без варианта / без опроса | Сообщение / сообщение / 404 | test_vote_with_foreign_option и др. |
| П11 | Изменение вариантов после голоса | Отказ, в форме сохранённые значения | test_poll_locked_after_first_vote |
| П12 | Удаление публикации с опросом | Строк в poll, poll_option, poll_vote нет | test_delete_post_removes_poll |
| П13 | Изменение опроса до первого голоса | Вопрос и варианты заменены, id опроса прежний | test_edit_poll_before_votes |
| П14 | Повторное удаление уже удалённого опроса | Переход на /1 без ошибки | test_delete_missing_poll |

## Результаты (20.12.2026)

`pytest`: 58 passed (24 исходных + 34 модуля опросов), 0 failed.
Покрытие (`pytest --cov=flaskr`): polls.py 100 %, poll_views.py 100 %, всего 100 %.
`flake8 --max-line-length 88 flaskr tests`: замечаний нет.
