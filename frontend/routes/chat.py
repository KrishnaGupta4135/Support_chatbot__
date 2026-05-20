"""User-facing chat page + AJAX endpoints that proxy to the backend."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request, session

import api_client

chat_bp = Blueprint("chat", __name__)


@chat_bp.get("/chat")
def index():
    """Render the chat page. History is fetched in the browser via ``/chat/history``."""
    return render_template("chat.html", session_id=session["chat_session_id"])


@chat_bp.get("/chat/history")
def history():
    sid = session["chat_session_id"]
    try:
        msgs = api_client.get(f"/api/chat/history/{sid}")
    except api_client.BackendError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    return jsonify(msgs)


@chat_bp.post("/chat/send")
def send():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Empty message."}), 400
    sid = session["chat_session_id"]
    try:
        resp = api_client.post(
            "/api/chat/message",
            json={"session_id": sid, "message": message},
        )
    except api_client.BackendError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    return jsonify(resp)


@chat_bp.post("/chat/feedback/<int:message_id>")
def feedback(message_id: int):
    payload = request.get_json(silent=True) or {}
    score = int(payload.get("score") or 0)
    if score not in (-1, 1):
        return jsonify({"error": "score must be -1 or 1"}), 400
    try:
        api_client.post(
            f"/api/chat/feedback/{message_id}",
            json={"score": score, "comment": payload.get("comment")},
        )
    except api_client.BackendError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    return jsonify({"ok": True})


@chat_bp.post("/chat/upload")
def upload():
    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"error": "No file provided."}), 400
    data = file.read()
    try:
        doc = api_client.upload_file(
            "/api/documents",
            filename=file.filename,
            content_type=file.mimetype or "",
            data=data,
        )
    except api_client.BackendError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    return jsonify(doc)
