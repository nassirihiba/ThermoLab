from flask import Flask, flash, redirect, render_template, request, session, url_for
from functools import wraps
from pathlib import Path
from werkzeug.security import check_password_hash, generate_password_hash
import os
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "thermo.db"

app = Flask(__name__, template_folder="templates")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "thermo-secret-key-change-me")


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_user_table():
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


def get_antoine_coefficients(component, temperature_k):
    conn = get_db_connection()
    row = conn.execute(
        """
        SELECT *
        FROM antoine_coefficients
        WHERE component = ?
          AND ? BETWEEN t_min_k AND t_max_k
        ORDER BY (t_max_k - t_min_k) ASC
        LIMIT 1
        """,
        (component, temperature_k),
    ).fetchone()
    conn.close()
    return row


def get_supported_ranges(component):
    conn = get_db_connection()
    rows = conn.execute(
        """
        SELECT t_min_k, t_max_k
        FROM antoine_coefficients
        WHERE component = ?
        ORDER BY t_min_k
        """,
        (component,),
    ).fetchall()
    conn.close()
    return rows


def format_ranges(rows):
    return ", ".join([f"{row['t_min_k']:.2f} K à {row['t_max_k']:.2f} K" for row in rows])


def calculate_psat_kpa(A, B, C, temperature_k):
    p_bar = 10 ** (A - (B / (temperature_k + C)))
    return p_bar * 100


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Veuillez vous connecter pour accéder à l'application.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped_view


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None

    conn = get_db_connection()
    user = conn.execute(
        "SELECT id, full_name, email, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    return user


@app.context_processor
def inject_user():
    return {"current_user": get_current_user()}


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))

    form_data = {"full_name": "", "email": ""}

    if request.method == "POST":
        form_data["full_name"] = request.form.get("full_name", "").strip()
        form_data["email"] = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        try:
            if len(form_data["full_name"]) < 3:
                raise ValueError("Le nom complet doit contenir au moins 3 caractères.")
            if "@" not in form_data["email"] or "." not in form_data["email"]:
                raise ValueError("Veuillez saisir une adresse email valide.")
            if len(password) < 6:
                raise ValueError("Le mot de passe doit contenir au moins 6 caractères.")
            if password != confirm_password:
                raise ValueError("La confirmation du mot de passe ne correspond pas.")

            conn = get_db_connection()
            existing_user = conn.execute(
                "SELECT id FROM users WHERE email = ?", (form_data["email"],)
            ).fetchone()
            if existing_user:
                conn.close()
                raise ValueError("Cet email est déjà utilisé.")

            conn.execute(
                "INSERT INTO users (full_name, email, password_hash) VALUES (?, ?, ?)",
                (form_data["full_name"], form_data["email"], generate_password_hash(password)),
            )
            conn.commit()
            conn.close()

            flash("Compte créé avec succès. Connectez-vous pour continuer.", "success")
            return redirect(url_for("login"))
        except ValueError as exc:
            flash(str(exc), "danger")
        except Exception as exc:
            flash(f"Erreur inattendue : {exc}", "danger")

    return render_template("register.html", form_data=form_data)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))

    form_data = {"email": ""}

    if request.method == "POST":
        form_data["email"] = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            if not form_data["email"] or not password:
                raise ValueError("Veuillez remplir l'email et le mot de passe.")

            conn = get_db_connection()
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?", (form_data["email"],)
            ).fetchone()
            conn.close()

            if user is None or not check_password_hash(user["password_hash"], password):
                raise ValueError("Identifiants invalides.")

            session["user_id"] = user["id"]
            flash(f"Bienvenue {user['full_name']} !", "success")
            return redirect(url_for("index"))
        except ValueError as exc:
            flash(str(exc), "danger")
        except Exception as exc:
            flash(f"Erreur inattendue : {exc}", "danger")

    return render_template("login.html", form_data=form_data)


@app.route("/logout")
def logout():
    session.clear()
    flash("Vous avez été déconnecté avec succès.", "info")
    return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    result = None
    form_data = {"x1": "0.40", "temperature": "80"}

    if request.method == "POST":
        form_data["x1"] = request.form.get("x1", "").strip()
        form_data["temperature"] = request.form.get("temperature", "").strip()

        try:
            if form_data["x1"] == "":
                raise ValueError("Veuillez saisir x1.")
            if form_data["temperature"] == "":
                raise ValueError("Veuillez saisir la température.")

            x1 = float(form_data["x1"])
            temperature_c = float(form_data["temperature"])

            if not (0 <= x1 <= 1):
                raise ValueError("x1 doit être compris entre 0 et 1.")

            x2 = 1 - x1
            temperature_k = temperature_c + 273.15

            benzene = get_antoine_coefficients("benzene", temperature_k)
            toluene = get_antoine_coefficients("toluene", temperature_k)

            if benzene is None or toluene is None:
                benzene_ranges = format_ranges(get_supported_ranges("benzene"))
                toluene_ranges = format_ranges(get_supported_ranges("toluene"))
                raise ValueError(
                    "Température hors domaine de validité.\n"
                    f"Plages benzène : {benzene_ranges}\n"
                    f"Plages toluène : {toluene_ranges}"
                )

            psat_benzene = calculate_psat_kpa(benzene["A"], benzene["B"], benzene["C"], temperature_k)
            psat_toluene = calculate_psat_kpa(toluene["A"], toluene["B"], toluene["C"], temperature_k)

            p_bulle = x1 * psat_benzene + x2 * psat_toluene
            y1 = (x1 * psat_benzene) / p_bulle
            y2 = (x2 * psat_toluene) / p_bulle
            alpha_12 = psat_benzene / psat_toluene
            sum_y = y1 + y2
            deviation = abs(1 - sum_y)
            dominant_phase = "Le benzène est plus enrichi dans la phase vapeur." if y1 > y2 else "Le toluène domine davantage dans la phase vapeur."

            result = {
                "temperature_c": round(temperature_c, 2),
                "temperature_k": round(temperature_k, 2),
                "x1": round(x1, 4),
                "x2": round(x2, 4),
                "psat_benzene": round(psat_benzene, 3),
                "psat_toluene": round(psat_toluene, 3),
                "p_bulle": round(p_bulle, 3),
                "y1": round(y1, 4),
                "y2": round(y2, 4),
                "sum_y": round(sum_y, 6),
                "deviation": round(deviation, 8),
                "alpha_12": round(alpha_12, 4),
                "dominant_phase": dominant_phase,
                "benzene_coeffs": {
                    "A": benzene["A"],
                    "B": benzene["B"],
                    "C": benzene["C"],
                    "range": f"{benzene['t_min_k']:.2f} K à {benzene['t_max_k']:.2f} K",
                },
                "toluene_coeffs": {
                    "A": toluene["A"],
                    "B": toluene["B"],
                    "C": toluene["C"],
                    "range": f"{toluene['t_min_k']:.2f} K à {toluene['t_max_k']:.2f} K",
                },
            }
            flash("Calcul effectué avec succès.", "success")
        except ValueError as exc:
            flash(str(exc), "danger")
        except Exception as exc:
            flash(f"Une erreur inattendue est survenue : {exc}", "danger")

    return render_template("index.html", result=result, form_data=form_data)


ensure_user_table()

if __name__ == "__main__":
    app.run(debug=True)
