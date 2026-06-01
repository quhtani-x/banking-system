import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (Flask, g, render_template, request, redirect,
                   url_for, session, flash)
from werkzeug.security import generate_password_hash, check_password_hash
# DISCLAIMER , some  comments has been added by Ai as my code didnt have much comments and i told the Ai to explain the code , also remove dead commented code

# a little online bank. you can register, log in, deposit, withdraw and
# transfer money to other users. everything is stored in sqlite and
# passwords are hashed (never plain text for obvious reasons lol).

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-key-change-me")
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank.db")


# ---------- database helpers ----------

def db():
    # one connection per request
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close(exc):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    # users hold the balance, transactions are the history log
    conn = sqlite3.connect(DB)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            amount REAL NOT NULL,
            note TEXT,
            created TEXT NOT NULL
        );
    """)
    conn.commit()
    conn.close()


def log_tx(user_id, kind, amount, note=""):
    # write one row into the history
    db().execute(
        "INSERT INTO transactions (user_id, kind, amount, note, created) "
        "VALUES (?,?,?,?,?)",
        (user_id, kind, amount, note, datetime.now().strftime("%Y-%m-%d %H:%M")),
    )


# ---------- auth ----------

def login_required(view):
    # decorator so pages kick you out if youre not logged in
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user():
    return db().execute("SELECT * FROM users WHERE id=?",
                        (session["user_id"],)).fetchone()


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        if not username or not password:
            flash("fill in both fields")
        else:
            try:
                # hash the password before saving it
                db().execute(
                    "INSERT INTO users (username, password) VALUES (?,?)",
                    (username, generate_password_hash(password)),
                )
                db().commit()
                flash("account made, you can log in now")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("that username is taken")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = db().execute("SELECT * FROM users WHERE username=?",
                            (request.form["username"],)).fetchone()
        # check the username exists and the password matches the hash
        if user and check_password_hash(user["password"], request.form["password"]):
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        flash("wrong username or password")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- money stuff ----------

@app.route("/")
@login_required
def dashboard():
    user = current_user()
    # show the last 10 transactions
    txs = db().execute(
        "SELECT * FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT 10",
        (user["id"],)).fetchall()
    return render_template("dashboard.html", user=user, txs=txs)


@app.route("/deposit", methods=["POST"])
@login_required
def deposit():
    amount = float(request.form["amount"])
    if amount <= 0:
        flash("amount has to be positive")
        return redirect(url_for("dashboard"))
    user = current_user()
    db().execute("UPDATE users SET balance=balance+? WHERE id=?", (amount, user["id"]))
    log_tx(user["id"], "deposit", amount)
    db().commit()
    flash(f"deposited {amount:.2f}")
    return redirect(url_for("dashboard"))


@app.route("/withdraw", methods=["POST"])
@login_required
def withdraw():
    amount = float(request.form["amount"])
    user = current_user()
    if amount <= 0:
        flash("amount has to be positive")
    elif amount > user["balance"]:
        flash("not enough money")  # cant go negative
    else:
        db().execute("UPDATE users SET balance=balance-? WHERE id=?", (amount, user["id"]))
        log_tx(user["id"], "withdraw", -amount)
        db().commit()
        flash(f"withdrew {amount:.2f}")
    return redirect(url_for("dashboard"))


@app.route("/transfer", methods=["POST"])
@login_required
def transfer():
    amount = float(request.form["amount"])
    to_name = request.form["to"].strip()
    user = current_user()
    target = db().execute("SELECT * FROM users WHERE username=?", (to_name,)).fetchone()

    if not target:
        flash("that user doesnt exist")
    elif target["id"] == user["id"]:
        flash("cant send money to yourself")
    elif amount <= 0:
        flash("amount has to be positive")
    elif amount > user["balance"]:
        flash("not enough money")
    else:
        # take from me, give to them, log both sides
        db().execute("UPDATE users SET balance=balance-? WHERE id=?", (amount, user["id"]))
        db().execute("UPDATE users SET balance=balance+? WHERE id=?", (amount, target["id"]))
        log_tx(user["id"], "transfer out", -amount, f"to {to_name}")
        log_tx(target["id"], "transfer in", amount, f"from {user['username']}")
        db().commit()
        flash(f"sent {amount:.2f} to {to_name}")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
