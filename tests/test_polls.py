"""Тесты модуля опросов (вариант 22).

В data.sql у публикации 1 (автор test) есть опрос «Which language?»
с вариантами Python (id 1), Java (id 2) и C# (id 3) без голосов.
"""
import json
import os

import pytest

from flaskr import polls
from flaskr.db import get_db

with open(
    os.path.join(os.path.dirname(__file__), "..", "test-data", "poll_cases.json"),
    encoding="utf-8",
) as f:
    CASES = json.load(f)


# ---------- модульные тесты чистых функций ----------


@pytest.mark.parametrize("case", CASES["valid"], ids=lambda c: c["name"])
def test_normalize_valid(case):
    question, options = polls.normalize_poll(case["question"], case["options"])
    assert question == case["expected_question"]
    assert options == case["expected_options"]


@pytest.mark.parametrize("case", CASES["invalid"], ids=lambda c: c["name"])
def test_normalize_invalid(case):
    with pytest.raises(polls.PollValidationError) as error:
        polls.normalize_poll(case["question"], case["options"])
    assert case["message"] in str(error.value)


def test_calculate_results():
    results, total = polls.calculate_results(
        [(1, "Python"), (2, "Java"), (3, "C#")], {1: 2, 3: 1}
    )
    assert total == 3
    assert [r["votes"] for r in results] == [2, 0, 1]
    assert [r["percent"] for r in results] == [66.7, 0.0, 33.3]


def test_calculate_results_without_votes():
    results, total = polls.calculate_results([(1, "Да"), (2, "Нет")], {})
    assert total == 0
    assert all(r["percent"] == 0 for r in results)


# ---------- интеграционные тесты через тестовый клиент ----------


def test_detail_shows_poll_form(client, auth):
    auth.login("other", "other")
    response = client.get("/1")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Which language?" in page
    assert 'name="option_id"' in page


def test_guest_sees_poll_without_form(client):
    page = client.get("/1").get_data(as_text=True)
    assert "Which language?" in page
    assert 'name="option_id"' not in page
    assert "чтобы проголосовать" in page


def test_detail_not_found(client):
    assert client.get("/5").status_code == 404


def test_create_poll(client, auth, app):
    auth.login()
    client.post("/create", data={"title": "second", "body": ""})
    response = client.post(
        "/2/poll",
        data={
            "question": " Лучший день? ",
            "option": ["Суббота", " Воскресенье ", "", ""],
        },
    )
    assert response.headers["Location"] == "/2"
    with app.app_context():
        poll = polls.get_poll(2)
        assert poll["question"] == "Лучший день?"
        assert [o["text"] for o in poll["options"]] == ["Суббота", "Воскресенье"]


def test_edit_poll_before_votes(client, auth, app):
    auth.login()
    response = client.post(
        "/1/poll", data={"question": "Which IDE?", "option": ["VS Code", "PyCharm"]}
    )
    assert response.headers["Location"] == "/1"
    with app.app_context():
        poll = polls.get_poll(1)
        assert poll["id"] == 1
        assert poll["question"] == "Which IDE?"
        assert [o["text"] for o in poll["options"]] == ["VS Code", "PyCharm"]
        count = get_db().execute("SELECT COUNT(*) FROM poll_option").fetchone()[0]
        assert count == 2


def test_delete_missing_poll(client, auth, app):
    auth.login()
    client.post("/1/poll/delete")
    response = client.post("/1/poll/delete")
    assert response.headers["Location"] == "/1"
    with app.app_context():
        assert polls.delete_poll(1) is False


def test_edit_poll_validation(client, auth):
    auth.login()
    response = client.post("/1/poll", data={"question": "Q", "option": ["один"]})
    assert "не менее двух" in response.get_data(as_text=True)


def test_only_author_edits_poll(client, auth):
    auth.login("other", "other")
    assert client.get("/1/poll").status_code == 403
    assert client.post("/1/poll/delete").status_code == 403


@pytest.mark.parametrize("path", ("/1/poll", "/1/poll/delete", "/1/vote"))
def test_poll_login_required(client, path):
    response = client.post(path)
    assert response.headers["Location"] == "/auth/login"


def test_vote_and_results(client, auth, app):
    auth.login("other", "other")
    response = client.post("/1/vote", data={"option_id": 2}, follow_redirects=True)
    page = response.get_data(as_text=True)
    assert "Ваш голос учтён." in page
    assert "Всего голосов: 1" in page
    assert 'name="option_id"' not in page
    with app.app_context():
        assert polls.get_user_vote(1, 2) == 2


def test_repeat_vote_rejected(client, auth, app):
    auth.login("other", "other")
    client.post("/1/vote", data={"option_id": 1})
    response = client.post("/1/vote", data={"option_id": 3}, follow_redirects=True)
    assert "уже проголосовали" in response.get_data(as_text=True)
    with app.app_context():
        poll = polls.get_poll(1)
        assert poll["total"] == 1
        assert polls.get_user_vote(1, 2) == 1


def test_vote_with_foreign_option(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO post (title, body, author_id) VALUES ('p2', '', 2)")
        db.execute("INSERT INTO poll (post_id, question) VALUES (2, 'Q2')")
        db.execute(
            "INSERT INTO poll_option (poll_id, position, text)"
            " VALUES (2, 1, 'A'), (2, 2, 'B')"
        )
        db.commit()
    auth.login("other", "other")
    # вариант 4 принадлежит опросу публикации 2, а не 1
    response = client.post("/1/vote", data={"option_id": 4}, follow_redirects=True)
    assert "не относится к этому опросу" in response.get_data(as_text=True)


def test_vote_without_option(client, auth):
    auth.login("other", "other")
    response = client.post("/1/vote", data={}, follow_redirects=True)
    assert "Выберите вариант ответа." in response.get_data(as_text=True)


def test_vote_on_post_without_poll(client, auth):
    auth.login()
    client.post("/create", data={"title": "no poll", "body": ""})
    assert client.post("/2/vote", data={"option_id": 1}).status_code == 404


def test_poll_locked_after_first_vote(client, auth, app):
    auth.login("other", "other")
    client.post("/1/vote", data={"option_id": 1})
    auth.logout()
    auth.login()
    page = client.get("/1/poll").get_data(as_text=True)
    assert "Изменять вопрос и варианты нельзя" in page
    response = client.post(
        "/1/poll", data={"question": "Which language?", "option": ["Python", "Go"]}
    )
    page = response.get_data(as_text=True)
    assert "изменять вопрос и варианты нельзя" in page
    # отклонённое значение не подставляется в заблокированную форму
    assert 'value="Go"' not in page
    assert 'value="Java"' in page
    with app.app_context():
        assert [o["text"] for o in polls.get_poll(1)["options"]] == [
            "Python",
            "Java",
            "C#",
        ]


def test_unchanged_poll_saved_after_vote(client, auth):
    auth.login("other", "other")
    client.post("/1/vote", data={"option_id": 1})
    auth.logout()
    auth.login()
    response = client.post(
        "/1/poll",
        data={"question": "Which language?", "option": ["Python", "Java", "C#", ""]},
    )
    assert response.headers["Location"] == "/1"


def test_delete_poll_without_votes(client, auth, app):
    auth.login()
    client.post("/1/poll/delete")
    with app.app_context():
        assert polls.get_poll(1) is None


def test_delete_poll_with_votes_rejected(client, auth, app):
    auth.login("other", "other")
    client.post("/1/vote", data={"option_id": 1})
    auth.logout()
    auth.login()
    response = client.post("/1/poll/delete", follow_redirects=True)
    assert "удалить нельзя" in response.get_data(as_text=True)
    with app.app_context():
        assert polls.get_poll(1) is not None


def test_delete_post_removes_poll(client, auth, app):
    auth.login("other", "other")
    client.post("/1/vote", data={"option_id": 1})
    auth.logout()
    auth.login()
    client.post("/1/delete")
    with app.app_context():
        db = get_db()
        for table in ("poll", "poll_option", "poll_vote"):
            assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_index_marks_posts_with_poll(client):
    page = client.get("/").get_data(as_text=True)
    assert 'href="/1"' in page
    assert "poll-badge" in page
