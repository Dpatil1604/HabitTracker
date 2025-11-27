from flask import Flask, render_template, request, redirect, session, url_for
from database import get_db_connection
import sqlite3
import pandas as pd
import matplotlib
matplotlib.use('Agg')

import matplotlib.pyplot as plt
import os
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "your_secret_key"

# -----------------------
# Helper functions for charts
# -----------------------
def generate_task_chart(user_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT created_at, COUNT(*) 
        FROM tasks 
        WHERE is_done=1 AND user_id=? AND created_at >= DATE('now','-7 days')
        GROUP BY created_at
    """, (user_id,))
    data = cur.fetchall()
    conn.close()

    today = datetime.today().date()
    dates = [(today - timedelta(days=i)).isoformat() for i in reversed(range(7))]

    if data:
        df = pd.DataFrame(data, columns=["date", "count"])
        df = pd.DataFrame({"date": dates}).merge(df, on="date", how="left").fillna(0)
    else:
        df = pd.DataFrame({"date": dates, "count": [0]*7})

    os.makedirs("static/charts", exist_ok=True)
    plt.figure(figsize=(6,4))
    plt.bar(df["date"], df["count"], color='skyblue')
    plt.title("Weekly Completed Tasks")
    plt.xlabel("Date")
    plt.ylabel("Completed Tasks")
    plt.ylim(0, max(df["count"].max(), 1))
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig("static/charts/task_weekly.png")
    plt.close()

def generate_habit_chart(user_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT date, COUNT(*) 
        FROM habit_status hs
        JOIN habits h ON hs.habit_id = h.habit_id
        WHERE completed=1 AND h.user_id=? AND date >= DATE('now','-7 days')
        GROUP BY date
    """, (user_id,))
    data = cur.fetchall()
    conn.close()

    today = datetime.today().date()
    dates = [(today - timedelta(days=i)).isoformat() for i in reversed(range(7))]

    if data:
        df = pd.DataFrame(data, columns=["date", "count"])
        df = pd.DataFrame({"date": dates}).merge(df, on="date", how="left").fillna(0)
    else:
        df = pd.DataFrame({"date": dates, "count": [0]*7})

    os.makedirs("static/charts", exist_ok=True)
    plt.figure(figsize=(6,4))
    plt.plot(df["date"], df["count"], marker='o', color='green')
    plt.title("Weekly Habit Completion")
    plt.xlabel("Date")
    plt.ylabel("Completed Habits")
    plt.ylim(0, max(df["count"].max(), 1))
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig("static/charts/habit_weekly.png")
    plt.close()


# -----------------------
# Login Required Decorator
# -----------------------
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


# -----------------------
# Routes
# -----------------------
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO users(name,email,password) VALUES (?,?,?)",
                        (name,email,password))
            conn.commit()
        except sqlite3.IntegrityError:
            return "Email already exists!"
        finally:
            conn.close()
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email = request.form["email"]
        password = request.form["password"]
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email=? AND password=?", (email,password))
        user = cur.fetchone()
        conn.close()
        if user:
            session["user_id"] = user["user_id"]
            session["name"] = user["name"]
            return redirect(url_for("dashboard"))
        else:
            return "Invalid Email or Password!"
    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
    generate_task_chart(session["user_id"])
    generate_habit_chart(session["user_id"])

    conn = get_db_connection()
    cur = conn.cursor()

    # Tasks
    cur.execute("SELECT COUNT(*) FROM tasks WHERE user_id=?", (session["user_id"],))
    total_tasks = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM tasks WHERE user_id=? AND is_done=1 AND created_at=DATE('now')",
                (session["user_id"],))
    completed_tasks = cur.fetchone()[0]

    # Habits
    cur.execute("SELECT COUNT(*) FROM habits WHERE user_id=?", (session["user_id"],))
    total_habits = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*) 
        FROM habit_status hs
        JOIN habits h ON hs.habit_id = h.habit_id
        WHERE h.user_id=? AND hs.date=DATE('now') AND hs.completed=1
    """, (session["user_id"],))
    completed_habits = cur.fetchone()[0]

    # Habit streaks
    habit_streaks = {}
    cur.execute("SELECT habit_id, habit_name FROM habits WHERE user_id=?", (session["user_id"],))
    habits = cur.fetchall()
    for h in habits:
        habit_id, habit_name = h["habit_id"], h["habit_name"]
        cur.execute("SELECT date FROM habit_status WHERE habit_id=? AND completed=1 ORDER BY date DESC", (habit_id,))
        date_rows = cur.fetchall()
        dates = [datetime.strptime(row["date"], "%Y-%m-%d").date() for row in date_rows]
        streak = 0
        today = datetime.today().date()
        prev_date = None
        for i,d_date in enumerate(dates):
            if i==0 and d_date==today:
                streak +=1
                prev_date=d_date
                continue
            if prev_date and (prev_date - timedelta(days=1))==d_date:
                streak+=1
                prev_date=d_date
            else:
                break
        habit_streaks[habit_name]=streak

    conn.close()

    return render_template("dashboard.html",
                           name=session["name"],
                           total_tasks=total_tasks,
                           completed_tasks=completed_tasks,
                           total_habits=total_habits,
                           completed_habits=completed_habits,
                           habit_streaks=habit_streaks)


# -----------------------
# Tasks Routes
# -----------------------
@app.route("/tasks")
@login_required
def tasks():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE user_id=?", (session["user_id"],))
    tasks = cur.fetchall()
    conn.close()
    return render_template("tasks.html", tasks=tasks)


@app.route("/add_task", methods=["POST"])
@login_required
def add_task():
    task_title = request.form["task_title"]
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO tasks(user_id, task_title, is_done, created_at) VALUES (?,?,0,DATE('now'))",
                (session["user_id"],task_title))
    conn.commit()
    conn.close()
    return redirect(url_for("tasks"))


@app.route("/complete_task/<int:task_id>")
@login_required
def complete_task(task_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE tasks SET is_done=1 WHERE task_id=? AND user_id=?", (task_id, session["user_id"]))
    conn.commit()
    conn.close()
    return redirect(url_for("tasks"))


@app.route("/delete_task/<int:task_id>")
@login_required
def delete_task(task_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE task_id=? AND user_id=?", (task_id, session["user_id"]))
    conn.commit()
    conn.close()
    return redirect(url_for("tasks"))


# -----------------------
# Habits Routes
# -----------------------
@app.route("/habits")
@login_required
def habits():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT h.habit_id, h.habit_name, COALESCE(hs.completed,0) AS is_done
        FROM habits h
        LEFT JOIN habit_status hs ON h.habit_id=hs.habit_id AND hs.date=DATE('now')
        WHERE h.user_id=?
    """, (session["user_id"],))
    habits = cur.fetchall()
    conn.close()
    return render_template("habits.html", habits=habits)


@app.route("/add_habit", methods=["POST"])
@login_required
def add_habit():
    habit_name = request.form["habit_name"]
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO habits(user_id, habit_name, created_at) VALUES (?,?,DATE('now'))",
                (session["user_id"], habit_name))
    conn.commit()
    conn.close()
    return redirect(url_for("habits"))


@app.route("/complete_habit/<int:habit_id>")
@login_required
def complete_habit(habit_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO habit_status(habit_id, date, completed) VALUES (?, DATE('now'), 1)",
                (habit_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("habits"))



@app.route("/delete_habit/<int:habit_id>")
@login_required
def delete_habit(habit_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM habit_status WHERE habit_id=?", (habit_id,))
    cur.execute("DELETE FROM habits WHERE habit_id=? AND user_id=?", (habit_id, session["user_id"]))
    conn.commit()
    conn.close()
    return redirect(url_for("habits"))


# -----------------------
# Logout
# -----------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__=="__main__":
    app.run(debug=True)
