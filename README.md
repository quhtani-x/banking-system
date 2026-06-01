# Banking System

A small online bank built with Flask + SQLite. You can register, log in,
deposit, withdraw and transfer money to other users. Has a full web UI and
keeps a history of every transaction. Passwords are hashed, never stored as
plain text, and you can't overdraw or send money to yourself.

## features

- register / login with hashed passwords (werkzeug)
- dashboard with a live balance card
- deposit, withdraw, transfer between users
- transaction history log
- sessions so pages are protected (login required)

## run

```bash
pip install flask
python app.py
```

then open http://127.0.0.1:5000 . register two accounts to try a transfer.

tip: set a real secret key with `set SECRET_KEY=something` before running.

tags: python, flask, backend, sqlite, auth

one of my bigger projects, wanted to see if i could do a full login + money system.
