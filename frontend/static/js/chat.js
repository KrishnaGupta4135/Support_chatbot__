// Minimal chat client. Talks to the Flask frontend only — Flask proxies to
// the FastAPI backend with the user's JWT (kept in the server-side session).

(function () {
  const endpoints = window.CHAT_ENDPOINTS;
  const messagesEl = document.getElementById("messages");
  const formEl = document.getElementById("chat-form");
  const inputEl = document.getElementById("message-input");
  const sendBtn = document.getElementById("send-btn");
  const fileInput = document.getElementById("file-input");
  const uploadStatus = document.getElementById("upload-status");

  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function renderMessage(msg) {
    const row = document.createElement("div");
    const isUser = msg.sender_type === "user";
    const isAgent = msg.sender_type === "agent";
    row.className = "msg-row" + (isUser ? " user" : "");

    const bubble = document.createElement("div");
    bubble.className = isUser ? "bubble-user" : isAgent ? "bubble-agent" : "bubble-bot";
    bubble.innerHTML = escapeHtml(msg.content || "").replace(/\n/g, "<br/>");

    if (!isUser && msg.sources && msg.sources.length) {
      const src = document.createElement("div");
      src.className = "sources";
      src.innerHTML =
        "<strong>Sources</strong><br/>" +
        msg.sources
          .slice(0, 3)
          .map((s) => `• ${escapeHtml(s.filename || "doc-" + s.document_id)} (${s.score.toFixed(2)})`)
          .join("<br/>");
      bubble.appendChild(src);
    }
    row.appendChild(bubble);

    if (msg.sender_type === "bot") {
      const fb = document.createElement("div");
      fb.className = "feedback";
      fb.innerHTML =
        '<button data-score="1">Helpful</button>' +
        '<button data-score="-1">Not helpful</button>';
      fb.addEventListener("click", async (e) => {
        const btn = e.target.closest("button");
        if (!btn) return;
        const score = parseInt(btn.dataset.score, 10);
        const url = endpoints.feedback.replace(/0$/, msg.id);
        await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ score }),
        });
        fb.textContent = "Thanks!";
      });
      row.appendChild(fb);
    }

    messagesEl.appendChild(row);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  async function loadHistory() {
    try {
      const resp = await fetch(endpoints.history);
      if (!resp.ok) return;
      const items = await resp.json();
      items.forEach(renderMessage);
    } catch (err) {
      console.error("history failed", err);
    }
  }

  async function sendMessage(text) {
    sendBtn.disabled = true;
    inputEl.disabled = true;
    try {
      const resp = await fetch(endpoints.send, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        renderMessage({ sender_type: "system", content: "Error: " + (data.error || resp.status) });
        return;
      }
      renderMessage(data.user_message);
      renderMessage(data.bot_message);
    } catch (err) {
      renderMessage({ sender_type: "system", content: "Network error: " + err.message });
    } finally {
      sendBtn.disabled = false;
      inputEl.disabled = false;
      inputEl.focus();
    }
  }

  formEl.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = inputEl.value.trim();
    if (!text) return;
    inputEl.value = "";
    renderMessage({ sender_type: "user", content: text });
    sendMessage(text);
  });

  if (fileInput) {
    fileInput.addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      uploadStatus.textContent = "Uploading " + file.name + "…";
      const fd = new FormData();
      fd.append("file", file);
      try {
        const resp = await fetch(endpoints.upload, { method: "POST", body: fd });
        const data = await resp.json();
        if (!resp.ok) {
          uploadStatus.textContent = "Upload failed: " + (data.error || resp.status);
          return;
        }
        uploadStatus.textContent =
          "Uploaded " + (data.filename || file.name) + " — indexing in the background.";
      } catch (err) {
        uploadStatus.textContent = "Upload failed: " + err.message;
      } finally {
        fileInput.value = "";
      }
    });
  }

  loadHistory();
  inputEl.focus();
})();
