"""Маршруты модуля опросов: настройка опроса автором и голосование."""
from flask import Blueprint
from flask import abort
from flask import flash
from flask import g
from flask import redirect
from flask import render_template
from flask import request
from flask import url_for

from . import polls
from .auth import login_required
from .blog import get_post
from .db import get_db

bp = Blueprint("polls", __name__)


@bp.route("/<int:post_id>/poll", methods=("GET", "POST"))
@login_required
def edit(post_id):
    """Создать или изменить опрос. Доступно только автору публикации."""
    post = get_post(post_id)
    poll = polls.get_poll(post_id)
    locked = poll is not None and poll["total"] > 0

    if request.method == "POST":
        try:
            question, options = polls.normalize_poll(
                request.form.get("question"), request.form.getlist("option")
            )
            polls.save_poll(post_id, question, options)
        except polls.PollError as error:
            flash(str(error))
        else:
            flash("Опрос сохранён.")
            return redirect(url_for("blog.detail", id=post_id))

    return render_template("polls/edit.html", post=post, poll=poll, locked=locked)


@bp.route("/<int:post_id>/poll/delete", methods=("POST",))
@login_required
def delete(post_id):
    """Открепить опрос, у которого ещё нет голосов."""
    get_post(post_id)
    try:
        removed = polls.delete_poll(post_id)
    except polls.PollError as error:
        flash(str(error))
        return redirect(url_for("polls.edit", post_id=post_id))

    if removed:
        get_db().commit()
        flash("Опрос удалён.")
    return redirect(url_for("blog.detail", id=post_id))


@bp.route("/<int:post_id>/vote", methods=("POST",))
@login_required
def vote(post_id):
    """Принять голос авторизованного пользователя."""
    get_post(post_id, check_author=False)
    poll = polls.get_poll(post_id)
    if poll is None:
        abort(404, "У публикации нет опроса.")

    option_id = request.form.get("option_id", type=int)
    if option_id is None:
        flash("Выберите вариант ответа.")
        return redirect(url_for("blog.detail", id=post_id))

    try:
        polls.cast_vote(poll["id"], option_id, g.user["id"])
    except polls.VoteError as error:
        flash(str(error))
    else:
        flash("Ваш голос учтён.")
    return redirect(url_for("blog.detail", id=post_id))
