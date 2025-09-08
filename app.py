from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
import matplotlib
matplotlib.use('Agg')  # Prevent GUI errors
import matplotlib.pyplot as plt
import io
import base64
import pandas as pd

app = Flask(__name__)
app.secret_key = "your_secret_key"

# ---------- DB Setup ----------
def init_db():
    conn = sqlite3.connect("budgetwise.db")
    cursor = conn.cursor()

    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            occupation TEXT,
            city_type TEXT
        )
    """)

    # Expenses table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            date TEXT,
            amount REAL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()

# ---------- User Management ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        occupation = request.form["occupation"]
        city_type = request.form["city_type"]

        conn = sqlite3.connect("budgetwise.db")
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password, occupation, city_type) VALUES (?, ?, ?, ?)",
                           (username, password, occupation, city_type))
            conn.commit()
        except:
            return "⚠️ Username already exists!"
        conn.close()
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("budgetwise.db")
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            session["user_id"] = user[0]
            session["username"] = user[1]
            return redirect(url_for("dashboard"))
        else:
            return "❌ Invalid credentials!"
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------- Expense Entry ----------
@app.route("/add_expense", methods=["POST"])
def add_expense():
    if "user_id" not in session:
        return redirect(url_for("login"))

    date = request.form["date"]
    amount = request.form["amount"]

    conn = sqlite3.connect("budgetwise.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO expenses (user_id, date, amount) VALUES (?, ?, ?)",
                   (session["user_id"], date, amount))
    conn.commit()
    conn.close()

    return redirect(url_for("dashboard"))

# ---------- Utility: Get Expenses ----------
def get_user_expenses(user_id):
    conn = sqlite3.connect("budgetwise.db")
    cursor = conn.cursor()
    cursor.execute("SELECT date, amount FROM expenses WHERE user_id=?", (user_id,))
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows, columns=["date", "amount"])
    df["date"] = pd.to_datetime(df["date"])
    df = df.groupby(df["date"].dt.to_period("M")).sum().reset_index()
    df["date"] = df["date"].astype(str)  # for display
    return df

# ---------- Dashboard with Graph ----------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    df = get_user_expenses(session["user_id"])

    if df.empty:
        return render_template("dashboard.html", username=session["username"], plot_url=None, tables=None)

    # Plot Line Chart
    plt.figure(figsize=(6,4))
    plt.plot(df["date"], df["amount"], marker="o", color="blue", label="Monthly Expenses")
    plt.title("Your Expenses Over Time")
    plt.xlabel("Month")
    plt.ylabel("Amount")
    plt.xticks(rotation=45)
    plt.legend()
    plt.tight_layout()

    # Save plot to base64 string
    img = io.BytesIO()
    plt.savefig(img, format="png")
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode("utf8")
    plt.close()

    return render_template("dashboard.html",
                           username=session["username"],
                           plot_url=plot_url,
                           tables=[df.to_html(classes='data')])

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
