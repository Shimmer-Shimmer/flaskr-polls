Flaskr
======

The basic blog app built in the Flask [tutorial](https://flask.palletsprojects.com/tutorial/).


Install
-------

    $ python3 -m venv .venv
    $ . .venv/bin/activate
    $ pip install -e .


Run
---

    $ flask --app flaskr init-db
    $ flask --app flaskr run --debug

Open http://127.0.0.1:5000 in a browser.


Test
----

    $ pip install '.[test]'
    $ pytest
