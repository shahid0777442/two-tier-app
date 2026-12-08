import os
import time

import pymysql
from flask import Flask, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-me")

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "laptopuser"),
    "password": os.getenv("MYSQL_PASSWORD", "laptoppass"),
    "database": os.getenv("MYSQL_DATABASE", "laptopdb"),
}


def get_conn():
    return pymysql.connect(
        **DB_CONFIG, cursorclass=pymysql.cursors.DictCursor, autocommit=True
    )


def init_db():
    """Table banata hai aur sample data daalta hai. MySQL ready hone tak retry karta hai."""
    for attempt in range(1, 31):
        try:
            conn = get_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS laptops (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        brand VARCHAR(50) NOT NULL,
                        model VARCHAR(100) NOT NULL,
                        processor VARCHAR(100) NOT NULL,
                        ram_gb INT NOT NULL,
                        storage_gb INT NOT NULL,
                        price DECIMAL(10,2) NOT NULL,
                        stock INT NOT NULL DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                cur.execute("SELECT COUNT(*) AS c FROM laptops")
                if cur.fetchone()["c"] == 0:
                    cur.executemany(
                        "INSERT INTO laptops (brand, model, processor, ram_gb, storage_gb, price, stock) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        [
                            ("Dell", "XPS 13", "Intel Core i7", 16, 512, 1299.00, 10),
                            ("HP", "Pavilion 15", "Intel Core i5", 8, 512, 749.00, 15),
                            ("Lenovo", "ThinkPad E14", "AMD Ryzen 5", 16, 256, 689.00, 8),
                            ("Apple", "MacBook Air M2", "Apple M2", 8, 256, 1099.00, 5),
                        ],
                    )
            conn.close()
            print("Database ready.", flush=True)
            return
        except Exception as exc:
            print(f"DB not ready (attempt {attempt}/30): {exc}", flush=True)
            time.sleep(5)
    raise RuntimeError("MySQL se connect nahi ho saka")


init_db()


def form_values():
    f = request.form
    return (
        f["brand"].strip(),
        f["model"].strip(),
        f["processor"].strip(),
        int(f["ram_gb"]),
        int(f["storage_gb"]),
        float(f["price"]),
        int(f["stock"]),
    )


@app.route("/health")
def health():
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.close()
        return {"status": "ok"}, 200
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}, 500


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    conn = get_conn()
    with conn.cursor() as cur:
        if q:
            like = f"%{q}%"
            cur.execute(
                "SELECT * FROM laptops WHERE brand LIKE %s OR model LIKE %s OR processor LIKE %s ORDER BY id DESC",
                (like, like, like),
            )
        else:
            cur.execute("SELECT * FROM laptops ORDER BY id DESC")
        laptops = cur.fetchall()
    conn.close()
    return render_template("index.html", laptops=laptops, q=q, edit=None)


@app.route("/add", methods=["POST"])
def add():
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO laptops (brand, model, processor, ram_gb, storage_gb, price, stock) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            form_values(),
        )
    conn.close()
    flash("Laptop add ho gaya.")
    return redirect(url_for("index"))


@app.route("/edit/<int:laptop_id>", methods=["GET", "POST"])
def edit(laptop_id):
    conn = get_conn()
    with conn.cursor() as cur:
        if request.method == "POST":
            cur.execute(
                "UPDATE laptops SET brand=%s, model=%s, processor=%s, ram_gb=%s, "
                "storage_gb=%s, price=%s, stock=%s WHERE id=%s",
                form_values() + (laptop_id,),
            )
            conn.close()
            flash("Laptop update ho gaya.")
            return redirect(url_for("index"))
        cur.execute("SELECT * FROM laptops WHERE id=%s", (laptop_id,))
        item = cur.fetchone()
        cur.execute("SELECT * FROM laptops ORDER BY id DESC")
        laptops = cur.fetchall()
    conn.close()
    if not item:
        return redirect(url_for("index"))
    return render_template("index.html", laptops=laptops, q="", edit=item)


@app.route("/delete/<int:laptop_id>", methods=["POST"])
def delete(laptop_id):
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM laptops WHERE id=%s", (laptop_id,))
    conn.close()
    flash("Laptop delete ho gaya.")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
