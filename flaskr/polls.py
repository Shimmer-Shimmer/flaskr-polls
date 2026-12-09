"""Модуль опросов в публикациях (вариант 22).

Содержит проверку данных опроса, расчёт результатов и операции с базой
данных. Модуль не зависит от представлений Flask: маршруты находятся в
``poll_views.py``, а здесь только логика, которую можно проверять
отдельно.
"""
import sqlite3

from .db import get_db

MIN_OPTIONS = 2
MAX_OPTIONS = 4
MAX_QUESTION_LEN = 200
MAX_OPTION_LEN = 100


class PollError(Exception):
    """Базовая ошибка модуля опросов. Текст предназначен для пользователя."""


class PollValidationError(PollError):
    """Данные формы опроса не прошли проверку."""


class PollLockedError(PollError):
    """Опрос уже получил голоса, поэтому изменять его нельзя."""


class VoteError(PollError):
    """Голос не может быть принят."""


def normalize_poll(question, raw_options):
    """Проверить и привести к единому виду данные формы опроса.

    :param question: текст вопроса из формы
    :param raw_options: список строк из полей вариантов (пустые допускаются)
    :return: кортеж (вопрос, список вариантов) без лишних пробелов
    :raise PollValidationError: если данные не соответствуют требованиям
    """
    question = (question or "").strip()
    if not question:
        raise PollValidationError("Введите текст вопроса.")
    if len(question) > MAX_QUESTION_LEN:
        raise PollValidationError(
            f"Вопрос не должен быть длиннее {MAX_QUESTION_LEN} символов."
        )

    options = [(text or "").strip() for text in raw_options]
    options = [text for text in options if text]

    if len(options) < MIN_OPTIONS:
        raise PollValidationError("Укажите не менее двух вариантов ответа.")
    if len(options) > MAX_OPTIONS:
        raise PollValidationError("Допускается не более четырёх вариантов ответа.")

    seen = set()
    for text in options:
        if len(text) > MAX_OPTION_LEN:
            raise PollValidationError(
                f"Вариант ответа не должен быть длиннее {MAX_OPTION_LEN} символов."
            )
        key = text.casefold()
        if key in seen:
            raise PollValidationError(f"Вариант «{text}» указан дважды.")
        seen.add(key)

    return question, options


def calculate_results(options, counts):
    """Рассчитать количество и долю голосов по каждому варианту.

    :param options: последовательность пар (id варианта, текст) в порядке вывода
    :param counts: словарь {id варианта: число голосов}
    :return: кортеж (список словарей с полями id, text, votes, percent; всего голосов)
    """
    total = sum(counts.get(option_id, 0) for option_id, _ in options)
    results = []
    for option_id, text in options:
        votes = counts.get(option_id, 0)
        percent = round(votes * 100 / total, 1) if total else 0.0
        results.append(
            {"id": option_id, "text": text, "votes": votes, "percent": percent}
        )
    return results, total


def get_poll(post_id):
    """Получить опрос публикации вместе с результатами.

    :return: словарь с полями id, post_id, question, options, total или None
    """
    db = get_db()
    poll = db.execute(
        "SELECT id, post_id, question FROM poll WHERE post_id = ?", (post_id,)
    ).fetchone()
    if poll is None:
        return None

    options = db.execute(
        "SELECT id, text FROM poll_option WHERE poll_id = ? ORDER BY position",
        (poll["id"],),
    ).fetchall()
    rows = db.execute(
        "SELECT option_id, COUNT(*) AS votes FROM poll_vote"
        " WHERE poll_id = ? GROUP BY option_id",
        (poll["id"],),
    ).fetchall()
    counts = {row["option_id"]: row["votes"] for row in rows}
    results, total = calculate_results(
        [(row["id"], row["text"]) for row in options], counts
    )
    return {
        "id": poll["id"],
        "post_id": poll["post_id"],
        "question": poll["question"],
        "options": results,
        "total": total,
    }


def get_user_vote(poll_id, user_id):
    """Вернуть id варианта, выбранного пользователем, или None."""
    row = (
        get_db()
        .execute(
            "SELECT option_id FROM poll_vote WHERE poll_id = ? AND user_id = ?",
            (poll_id, user_id),
        )
        .fetchone()
    )
    return row["option_id"] if row else None


def save_poll(post_id, question, options):
    """Создать опрос публикации или заменить его, пока голосов нет.

    Данные должны быть предварительно проверены ``normalize_poll``.

    :return: id опроса
    :raise PollLockedError: если опрос уже получил хотя бы один голос
    """
    db = get_db()
    poll = get_poll(post_id)

    if poll is None:
        cursor = db.execute(
            "INSERT INTO poll (post_id, question) VALUES (?, ?)", (post_id, question)
        )
        poll_id = cursor.lastrowid
    else:
        poll_id = poll["id"]
        current = [option["text"] for option in poll["options"]]
        if poll["question"] == question and current == options:
            return poll_id
        if poll["total"] > 0:
            raise PollLockedError(
                "Опрос уже получил голоса: изменять вопрос и варианты нельзя."
            )
        db.execute("UPDATE poll SET question = ? WHERE id = ?", (question, poll_id))
        db.execute("DELETE FROM poll_option WHERE poll_id = ?", (poll_id,))

    db.executemany(
        "INSERT INTO poll_option (poll_id, position, text) VALUES (?, ?, ?)",
        [(poll_id, position, text) for position, text in enumerate(options, 1)],
    )
    db.commit()
    return poll_id


def delete_poll(post_id, force=False):
    """Удалить опрос публикации вместе с вариантами и голосами.

    Изменения не фиксируются: вызывающий код выполняет ``commit``.

    :param force: удалить даже при наличии голосов (используется при
        удалении самой публикации)
    :return: True, если опрос существовал
    :raise PollLockedError: если голоса есть, а ``force`` не задан
    """
    db = get_db()
    poll = get_poll(post_id)
    if poll is None:
        return False
    if poll["total"] > 0 and not force:
        raise PollLockedError("Опрос с голосами удалить нельзя.")

    db.execute("DELETE FROM poll_vote WHERE poll_id = ?", (poll["id"],))
    db.execute("DELETE FROM poll_option WHERE poll_id = ?", (poll["id"],))
    db.execute("DELETE FROM poll WHERE id = ?", (poll["id"],))
    return True


def cast_vote(poll_id, option_id, user_id):
    """Сохранить голос пользователя.

    :raise VoteError: если вариант не принадлежит опросу или пользователь
        уже голосовал
    """
    db = get_db()
    option = db.execute(
        "SELECT id FROM poll_option WHERE id = ? AND poll_id = ?",
        (option_id, poll_id),
    ).fetchone()
    if option is None:
        raise VoteError("Выбранный вариант не относится к этому опросу.")

    try:
        db.execute(
            "INSERT INTO poll_vote (poll_id, option_id, user_id) VALUES (?, ?, ?)",
            (poll_id, option_id, user_id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise VoteError("Вы уже проголосовали в этом опросе.") from None
