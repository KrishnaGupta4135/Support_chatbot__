"""Login / logout / register pages."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

import api_client

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    next_url = request.args.get("next") or request.form.get("next") or ""
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        if not email or not password:
            flash("Email and password are required.", "error")
            return render_template("login.html", next=next_url, email=email)
        try:
            _, me = api_client.login(email, password)
        except api_client.BackendError as exc:
            flash(str(exc) or "Invalid credentials.", "error")
            return render_template("login.html", next=next_url, email=email)

        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("admin.overview") if me.get("role") in ("admin", "agent") else url_for("chat.index"))

    if api_client.current_user():
        return redirect(url_for("chat.index"))
    return render_template("login.html", next=next_url)


@auth_bp.get("/logout")
def logout():
    api_client.logout()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        if not name or not email or len(password) < 8:
            flash("Name, email, and an 8+ char password are required.", "error")
            return render_template("register.html", name=name, email=email)
        try:
            api_client.post(
                "/api/auth/register",
                json={"name": name, "email": email, "password": password},
            )
            api_client.login(email, password)
        except api_client.BackendError as exc:
            flash(str(exc) or "Sign-up failed.", "error")
            return render_template("register.html", name=name, email=email)
        except Exception as exc:  # noqa: BLE001
            flash(f"Unexpected error: {exc}", "error")
            return render_template("register.html", name=name, email=email)
        flash("Welcome!", "info")
        return redirect(url_for("chat.index"))
    return render_template("register.html")
