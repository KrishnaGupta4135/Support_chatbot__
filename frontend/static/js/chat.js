// Production-grade chat client. Server-side proxy → FastAPI backend.
(function () {
  const endpoints = window.CHAT_ENDPOINTS;
  const userInitial = (window.CHAT_USER_INITIAL || "U").toUpperCase().slice(0, 1);

  const messagesEl = document.getElementById("messages");
  const formEl = document.getElementById("chat-form");
  const inputEl = document.getElementById("message-input");
  const sendBtn = document.getElementById("send-btn");
  const fileInput = document.getElementById("file-input");
  const uploadStatus = document.getElementById("upload-status");
  const emptyState = document.getElementById("empty-state");

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function timeAgo(ts) {
    if (!ts) return "";
    const d = new Date(ts);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function botAvatarHTML() {
    return '<span class="avatar"><i data-lucide="sparkles" style="width:1rem;height:1rem"></i></span>';
  }
  function userAvatarHTML() {
    return '<span class="avatar">' + escapeHtml(userInitial) + "</span>";
  }
  function agentAvatarHTML() {
    return '<span class="avatar" style="background:linear-gradient(135deg,#059669,#10b981)"><i data-lucide="headset" style="width:1rem;height:1rem"></i></span>';
  }

  function renderMessage(msg) {
    if (emptyState) emptyState.remove();

    const row = document.createElement("div");
    const isUser = msg.sender_type === "user";
    const isAgent = msg.sender_type === "agent";
    const isSystem = msg.sender_type === "system";
    row.className = "msg-row" + (isUser ? " user" : "");

    const avatarHTML = isUser ? userAvatarHTML() : isAgent ? agentAvatarHTML() : botAvatarHTML();
    row.insertAdjacentHTML("beforeend", avatarHTML);

    const bubbleWrap = document.createElement("div");
    bubbleWrap.style.display = "flex";
    bubbleWrap.style.flexDirection = "column";
    bubbleWrap.style.maxWidth = "75%";
    bubbleWrap.style.alignItems = isUser ? "flex-end" : "flex-start";

    const bubble = document.createElement("div");
    const cls = isUser ? "user" : isAgent ? "agent" : isSystem ? "system" : "bot";
    bubble.className = "bubble " + cls;
    bubble.innerHTML = escapeHtml(msg.content || "").replace(/\n/g, "<br/>");

    if (!isUser && msg.sources && msg.sources.length) {
      const src = document.createElement("div");
      src.className = "sources";
      const list = msg.sources
        .slice(0, 3)
        .map((s) => `• ${escapeHtml(s.filename || ("doc-" + s.document_id))} <span class="faint">(${s.score.toFixed(2)})</span>`)
        .join("<br/>");
      src.innerHTML = "<strong>Sources</strong><br/>" + list;
      bubble.appendChild(src);
    }
    bubbleWrap.appendChild(bubble);

    const meta = document.createElement("div");
    meta.className = "faint";
    meta.style.fontSize = "0.68rem";
    meta.style.marginTop = "0.3rem";
    meta.textContent = isUser
      ? "You · " + timeAgo(msg.timestamp || new Date().toISOString())
      : isAgent
      ? "Live agent · " + timeAgo(msg.timestamp || new Date().toISOString())
      : "Assistant · " + timeAgo(msg.timestamp || new Date().toISOString());
    bubbleWrap.appendChild(meta);

    if (msg.sender_type === "bot" && msg.id) {
      const fb = document.createElement("div");
      fb.className = "feedback";
      fb.innerHTML =
        '<button data-score="1" title="Helpful"><i data-lucide="thumbs-up"></i> Helpful</button>' +
        '<button data-score="-1" title="Not helpful"><i data-lucide="thumbs-down"></i> Not helpful</button>';
      fb.addEventListener("click", async (e) => {
        const btn = e.target.closest("button");
        if (!btn) return;
        const score = parseInt(btn.dataset.score, 10);
        const url = endpoints.feedback.replace(/0$/, msg.id);
        try {
          await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ score }),
          });
          fb.innerHTML = '<span class="faint" style="display:inline-flex;align-items:center;gap:.25rem"><i data-lucide="heart" style="width:.85rem;height:.85rem"></i> Thanks for the feedback!</span>';
          if (window.renderIcons) window.renderIcons();
        } catch {
          // ignore
        }
      });
      bubbleWrap.appendChild(fb);
    }

    row.appendChild(bubbleWrap);
    messagesEl.appendChild(row);
    if (window.renderIcons) window.renderIcons();
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function showTyping() {
    const row = document.createElement("div");
    row.id = "typing-row";
    row.className = "msg-row";
    row.innerHTML =
      botAvatarHTML() +
      '<div class="bubble bot"><div class="typing-indicator"><span></span><span></span><span></span></div></div>';
    messagesEl.appendChild(row);
    if (window.renderIcons) window.renderIcons();
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }
  function hideTyping() {
    const row = document.getElementById("typing-row");
    if (row) row.remove();
  }

  async function loadHistory() {
    try {
      const resp = await fetch(endpoints.history);
      if (!resp.ok) return;
      const items = await resp.json();
      if (Array.isArray(items) && items.length > 0) {
        items.forEach(renderMessage);
      }
    } catch (err) {
      console.error("history failed", err);
    }
  }

  async function sendMessage(text) {
    sendBtn.disabled = true;
    inputEl.disabled = true;
    showTyping();
    try {
      const resp = await fetch(endpoints.send, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });
      hideTyping();
      const data = await resp.json();
      if (!resp.ok) {
        renderMessage({ sender_type: "system", content: "⚠ " + (data.error || ("Error " + resp.status)) });
        return;
      }
      renderMessage(data.bot_message);
    } catch (err) {
      hideTyping();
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
    renderMessage({ sender_type: "user", content: text, timestamp: new Date().toISOString() });
    sendMessage(text);
  });

  if (fileInput) {
    fileInput.addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      uploadStatus.innerHTML = '<i data-lucide="loader-2" class="spin"></i> Uploading ' + escapeHtml(file.name) + "…";
      if (window.renderIcons) window.renderIcons();
      const fd = new FormData();
      fd.append("file", file);
      try {
        const resp = await fetch(endpoints.upload, { method: "POST", body: fd });
        const data = await resp.json();
        if (!resp.ok) {
          uploadStatus.textContent = "Upload failed: " + (data.error || resp.status);
          return;
        }
        uploadStatus.innerHTML =
          '<span style="color:var(--success)">' +
          '<i data-lucide="check-circle-2" style="width:.9rem;height:.9rem;vertical-align:-2px"></i> ' +
          escapeHtml(data.filename || file.name) +
          " uploaded — indexing in the background.</span>";
        if (window.renderIcons) window.renderIcons();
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
