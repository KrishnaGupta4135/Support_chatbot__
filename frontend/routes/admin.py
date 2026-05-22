"""Admin pages — every view requires an admin/agent role."""

from __future__ import annotations

from functools import wraps

from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

import api_client

admin_bp = Blueprint("admin", __name__)


def require_admin(*roles: str):
    allowed = roles or ("admin",)

    def deco(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = api_client.current_user()
            if not user:
                return redirect(url_for("auth.login", next=request.path))
            if user.get("role") not in allowed:
                flash("You don't have access to that page.", "error")
                return redirect(url_for("chat.index"))
            return view(*args, **kwargs)

        return wrapped

    return deco


# ───────────────────────── Overview / analytics ─────────────────────────
@admin_bp.get("/")
@require_admin("admin", "agent")
def overview():
    try:
        data = api_client.get("/api/analytics/overview", params={"days": 7})
    except api_client.BackendError:
        data = None
    return render_template("admin/overview.html", data=data)


@admin_bp.get("/analytics")
@require_admin("admin", "agent")
def analytics():
    days = int(request.args.get("days") or 7)
    try:
        data = api_client.get("/api/analytics/overview", params={"days": days})
    except api_client.BackendError:
        data = None
    return render_template("admin/analytics.html", data=data, days=days)


# ───────────────────────── Documents ────────────────────────────────────
@admin_bp.get("/documents")
@require_admin("admin", "agent")
def documents():
    try:
        docs = api_client.get("/api/documents")
    except api_client.BackendError:
        docs = []
    return render_template("admin/documents.html", documents=docs)


@admin_bp.post("/documents/upload")
@require_admin("admin", "agent")
def documents_upload():
    file = request.files.get("file")
    if file is None or not file.filename:
        flash("No file selected.", "error")
        return redirect(url_for("admin.documents"))
    try:
        api_client.upload_file(
            "/api/documents",
            filename=file.filename,
            content_type=file.mimetype or "",
            data=file.read(),
        )
        flash(f"Uploaded {file.filename}. Indexing in the background.", "info")
    except api_client.BackendError as exc:
        flash(f"Upload failed: {exc}", "error")
    return redirect(url_for("admin.documents"))


@admin_bp.post("/documents/url")
@require_admin("admin", "agent")
def documents_url():
    url = (request.form.get("url") or "").strip()
    title = (request.form.get("title") or "").strip() or None
    if not url:
        flash("Enter a URL to ingest.", "error")
        return redirect(url_for("admin.documents"))
    try:
        api_client.post("/api/documents/url", json={"url": url, "title": title})
        flash(f"Fetched {url}. Indexing in the background.", "info")
    except api_client.BackendError as exc:
        flash(f"URL ingest failed: {exc}", "error")
    return redirect(url_for("admin.documents"))


@admin_bp.post("/documents/<int:doc_id>/delete")
@require_admin("admin")
def documents_delete(doc_id: int):
    try:
        api_client.delete(f"/api/documents/{doc_id}")
        flash("Document deleted.", "info")
    except api_client.BackendError as exc:
        flash(f"Delete failed: {exc}", "error")
    return redirect(url_for("admin.documents"))


@admin_bp.post("/documents/<int:doc_id>/reindex")
@require_admin("admin")
def documents_reindex(doc_id: int):
    try:
        api_client.post(f"/api/documents/{doc_id}/reindex")
        flash("Reindex requested.", "info")
    except api_client.BackendError as exc:
        flash(f"Reindex failed: {exc}", "error")
    return redirect(url_for("admin.documents"))


# ───────────────────────── Intents ──────────────────────────────────────
@admin_bp.get("/intents")
@require_admin("admin")
def intents():
    try:
        rows = api_client.get("/api/intents")
    except api_client.BackendError:
        rows = []
    return render_template("admin/intents.html", intents=rows)


@admin_bp.post("/intents/create")
@require_admin("admin")
def intents_create():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Intent name is required.", "error")
        return redirect(url_for("admin.intents"))
    examples = [
        line.strip()
        for line in (request.form.get("training_examples") or "").splitlines()
        if line.strip()
    ]
    try:
        api_client.post(
            "/api/intents",
            json={
                "name": name,
                "description": request.form.get("description") or None,
                "training_examples": examples,
                "response_template": request.form.get("response_template") or None,
            },
        )
        flash(f"Intent {name!r} created.", "info")
    except api_client.BackendError as exc:
        flash(f"Failed: {exc}", "error")
    return redirect(url_for("admin.intents"))


@admin_bp.post("/intents/<int:intent_id>/delete")
@require_admin("admin")
def intents_delete(intent_id: int):
    try:
        api_client.delete(f"/api/intents/{intent_id}")
        flash("Intent deleted.", "info")
    except api_client.BackendError as exc:
        flash(f"Failed: {exc}", "error")
    return redirect(url_for("admin.intents"))


# ───────────────────────── API keys ─────────────────────────────────────
@admin_bp.get("/api-keys")
@require_admin("admin")
def api_keys():
    try:
        rows = api_client.get("/api/api-keys")
    except api_client.BackendError:
        rows = []
    return render_template("admin/api_keys.html", api_keys=rows)


@admin_bp.post("/api-keys/save")
@require_admin("admin")
def api_keys_save():
    provider = (request.form.get("provider") or "").strip()
    value = (request.form.get("value") or "").strip()
    if not provider or not value:
        flash("Provider and value are required.", "error")
        return redirect(url_for("admin.api_keys"))
    try:
        api_client.put(
            "/api/api-keys",
            json={"provider": provider, "value": value, "label": request.form.get("label") or None},
        )
        flash(f"Saved key for {provider!r}.", "info")
    except api_client.BackendError as exc:
        flash(f"Failed: {exc}", "error")
    return redirect(url_for("admin.api_keys"))


@admin_bp.post("/api-keys/<provider>/test")
@require_admin("admin")
def api_keys_test(provider: str):
    try:
        api_client.post(f"/api/api-keys/{provider}/test")
        flash(f"Test OK for {provider!r}.", "info")
    except api_client.BackendError as exc:
        flash(f"Test failed: {exc}", "error")
    return redirect(url_for("admin.api_keys"))


@admin_bp.post("/api-keys/<provider>/delete")
@require_admin("admin")
def api_keys_delete(provider: str):
    try:
        api_client.delete(f"/api/api-keys/{provider}")
        flash(f"Deleted {provider!r}.", "info")
    except api_client.BackendError as exc:
        flash(f"Failed: {exc}", "error")
    return redirect(url_for("admin.api_keys"))


# ───────────────────────── Users ────────────────────────────────────────
@admin_bp.get("/users")
@require_admin("admin")
def users():
    try:
        rows = api_client.get("/api/users")
    except api_client.BackendError:
        rows = []
    return render_template("admin/users.html", users=rows)


@admin_bp.post("/users/create")
@require_admin("admin")
def users_create():
    payload = {
        "name": (request.form.get("name") or "").strip(),
        "email": (request.form.get("email") or "").strip(),
        "password": request.form.get("password") or "",
        "role": request.form.get("role") or "user",
    }
    if not payload["name"] or not payload["email"] or len(payload["password"]) < 8:
        flash("Name, email and an 8+ char password are required.", "error")
        return redirect(url_for("admin.users"))
    try:
        api_client.post("/api/users", json=payload)
        flash("User created.", "info")
    except api_client.BackendError as exc:
        flash(f"Failed: {exc}", "error")
    return redirect(url_for("admin.users"))


# ───────────────────────── Live-agent inbox ────────────────────────────
@admin_bp.get("/agent")
@require_admin("admin", "agent")
def agent_inbox():
    try:
        queue = api_client.get("/api/agent/queue")
    except api_client.BackendError:
        queue = []
    return render_template("admin/agent_inbox.html", queue=queue)


@admin_bp.post("/agent/claim")
@require_admin("admin", "agent")
def agent_claim():
    try:
        conv = api_client.post("/api/agent/claim")
        flash(f"Claimed conversation {conv['session_id']}.", "info")
    except api_client.BackendError as exc:
        flash(f"Nothing to claim: {exc}", "error")
    return redirect(url_for("admin.agent_inbox"))


# JSON sub-API the inbox page polls.
@admin_bp.get("/agent/queue.json")
@require_admin("admin", "agent")
def agent_queue_json():
    try:
        return jsonify(api_client.get("/api/agent/queue"))
    except api_client.BackendError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
