/**
 * Retriva chat client.
 *
 * Talks exclusively to the Flask routes under /chat/*, which proxy to the
 * FastAPI backend. Keeps the same wire-format used today (do not change the
 * /chat/send and /chat/history contracts) so existing backend logic is
 * preserved.
 */
(function () {
  const endpoints = window.CHAT_ENDPOINTS;
  const userInitial = (window.CHAT_USER_INITIAL || "U").toUpperCase().slice(0, 1);
  const signedIn = !!window.CHAT_SIGNED_IN;
  let activeSid = window.CHAT_ACTIVE_SID || "";

  const $ = (id) => document.getElementById(id);
  const messagesEl   = $("messages");
  const formEl       = $("chat-form");
  const inputEl      = $("message-input");
  const sendBtn      = $("send-btn");
  const fileInput    = $("file-input");
  const uploadStatus = $("upload-status");
  const convListEl   = $("conv-list");
  const convSearchEl = $("conv-search");
  const activeTitle  = $("active-title");
  const activeSidEl  = $("active-sid");
  const sidebarEl    = $("conv-sidebar");

  // ───────────────────── utilities ─────────────────────
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }
  function timeLabel(ts) {
    if (!ts) return "";
    const d = new Date(ts);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function relTime(ts) {
    if (!ts) return "";
    const d = new Date(ts);
    const diff = (Date.now() - d.getTime()) / 1000;
    if (diff < 60)         return "just now";
    if (diff < 3600)       return Math.floor(diff / 60) + "m ago";
    if (diff < 86400)      return Math.floor(diff / 3600) + "h ago";
    if (diff < 86400 * 7)  return Math.floor(diff / 86400) + "d ago";
    return d.toLocaleDateString();
  }
  function showEmpty() {
    const e = $("empty-state");
    if (e) e.style.display = "";
  }
  const SUGGESTIONS = [
    { icon: "package",     label: "Track an order",     q: "Where is my order?" },
    { icon: "rotate-ccw",  label: "Returns & refunds",  q: "How do I return an item?" },
    { icon: "credit-card", label: "Payment methods",    q: "What payment methods do you accept?" },
    { icon: "key-round",   label: "Account access",     q: "How do I reset my password?" },
  ];

  function suggestionCardsHTML() {
    return (
      '<div class="suggestion-grid">' +
      SUGGESTIONS.map(
        (s) =>
          '<button class="suggestion-card" type="button" data-q="' + escapeHtml(s.q) + '">' +
            '<span class="suggestion-icon"><i data-lucide="' + s.icon + '"></i></span>' +
            '<span class="suggestion-text">' +
              '<span class="suggestion-label">' + escapeHtml(s.label) + '</span>' +
              '<span class="suggestion-prompt">' + escapeHtml(s.q) + '</span>' +
            "</span>" +
          "</button>"
      ).join("") +
      "</div>"
    );
  }

  function clearMessages() {
    messagesEl.innerHTML =
      '<div id="empty-state" class="empty-state">' +
      '<div class="empty-state-icon"><i data-lucide="message-circle"></i></div>' +
      '<div class="empty-state-title">How can we help?</div>' +
      '<p class="empty-state-sub">Pick a suggestion below or type your own question.</p>' +
      suggestionCardsHTML() +
      "</div>";
    if (window.renderIcons) window.renderIcons();
  }

  // ───────────────────── avatars / rendering ─────────────────────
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
    const empty = $("empty-state");
    if (empty) empty.remove();

    const row = document.createElement("div");
    const isUser  = msg.sender_type === "user";
    const isAgent = msg.sender_type === "agent";
    const isSystem = msg.sender_type === "system";
    row.className = "msg-row" + (isUser ? " user" : "");

    row.insertAdjacentHTML(
      "beforeend",
      isUser ? userAvatarHTML() : isAgent ? agentAvatarHTML() : botAvatarHTML()
    );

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
        .map((s) => `• ${escapeHtml(s.filename || ("doc-" + s.document_id))} <span class="faint">(${(s.score || 0).toFixed(2)})</span>`)
        .join("<br/>");
      src.innerHTML = "<strong>Sources</strong><br/>" + list;
      bubble.appendChild(src);
    }
    bubbleWrap.appendChild(bubble);

    const meta = document.createElement("div");
    meta.className = "faint";
    meta.style.fontSize = "0.68rem";
    meta.style.marginTop = "0.3rem";
    const who = isUser ? "You" : isAgent ? "Live agent" : "Retriva";
    meta.textContent = who + " · " + timeLabel(msg.timestamp || new Date().toISOString());
    bubbleWrap.appendChild(meta);

    if (msg.sender_type === "bot") {
      const actions = document.createElement("div");
      actions.className = "bubble-actions";
      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.innerHTML = '<i data-lucide="copy"></i> Copy';
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(msg.content || "");
          copyBtn.innerHTML = '<i data-lucide="check"></i> Copied';
          if (window.renderIcons) window.renderIcons();
          setTimeout(() => {
            copyBtn.innerHTML = '<i data-lucide="copy"></i> Copy';
            if (window.renderIcons) window.renderIcons();
          }, 1400);
        } catch {/* ignore */}
      });
      actions.appendChild(copyBtn);

      if (msg.id) {
        const upBtn = document.createElement("button");
        upBtn.type = "button";
        upBtn.dataset.score = "1";
        upBtn.innerHTML = '<i data-lucide="thumbs-up"></i>';
        upBtn.title = "Helpful";
        const downBtn = document.createElement("button");
        downBtn.type = "button";
        downBtn.dataset.score = "-1";
        downBtn.innerHTML = '<i data-lucide="thumbs-down"></i>';
        downBtn.title = "Not helpful";

        const onVote = async (btn) => {
          const score = parseInt(btn.dataset.score, 10);
          const url = endpoints.feedback.replace(/0$/, msg.id);
          try {
            await fetch(url, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ score }),
            });
            actions.querySelectorAll("button[data-score]").forEach((b) => b.remove());
            const thanks = document.createElement("span");
            thanks.className = "faint";
            thanks.style.display = "inline-flex";
            thanks.style.alignItems = "center";
            thanks.style.gap = "0.25rem";
            thanks.innerHTML = '<i data-lucide="heart" style="width:.85rem;height:.85rem"></i> Thanks for the feedback';
            actions.appendChild(thanks);
            if (window.renderIcons) window.renderIcons();
          } catch {/* ignore */}
        };
        upBtn.addEventListener("click", () => onVote(upBtn));
        downBtn.addEventListener("click", () => onVote(downBtn));
        actions.appendChild(upBtn);
        actions.appendChild(downBtn);
      }
      bubbleWrap.appendChild(actions);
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
    const row = $("typing-row");
    if (row) row.remove();
  }

  // ───────────────────── history + send ─────────────────────
  async function loadHistory() {
    try {
      const resp = await fetch(endpoints.history);
      if (!resp.ok) return;
      const items = await resp.json();
      if (Array.isArray(items) && items.length > 0) {
        const empty = $("empty-state");
        if (empty) empty.remove();
        items.forEach(renderMessage);
        // Title from first user message
        const firstUser = items.find((m) => m.sender_type === "user");
        if (firstUser && activeTitle) {
          activeTitle.textContent = firstUser.content.slice(0, 60) + (firstUser.content.length > 60 ? "…" : "");
        }
      } else {
        showEmpty();
        if (activeTitle) activeTitle.textContent = "Retriva · AI assistant";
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
      // Refresh sidebar so this conv bubbles to the top
      loadConversations();
    } catch (err) {
      hideTyping();
      renderMessage({ sender_type: "system", content: "Network error: " + err.message });
    } finally {
      sendBtn.disabled = false;
      inputEl.disabled = false;
      inputEl.focus();
    }
  }

  // ───────────────────── sidebar: list / new / switch / delete ─────────────────────
  let conversationsCache = [];

  async function loadConversations() {
    if (!convListEl) return;
    try {
      const resp = await fetch(endpoints.conversations);
      if (!resp.ok) {
        convListEl.innerHTML = '<div class="conv-empty">Sign in to keep a history.</div>';
        return;
      }
      const items = await resp.json();
      conversationsCache = Array.isArray(items) ? items : [];
      renderConversations(conversationsCache);
    } catch (err) {
      convListEl.innerHTML = '<div class="conv-empty">Couldn\u2019t load history.</div>';
    }
  }

  function renderConversations(items) {
    if (!convListEl) return;
    if (!signedIn) {
      convListEl.innerHTML = '<div class="conv-empty"><i data-lucide="info" style="width:1.2rem;height:1.2rem"></i><div style="margin-top:0.4rem">Sign in to keep a chat history.</div></div>';
      if (window.renderIcons) window.renderIcons();
      return;
    }
    if (!items.length) {
      convListEl.innerHTML = '<div class="conv-empty"><i data-lucide="message-square-plus" style="width:1.2rem;height:1.2rem"></i><div style="margin-top:0.4rem">No chats yet. Say hi to Retriva \u2192</div></div>';
      if (window.renderIcons) window.renderIcons();
      return;
    }
    convListEl.innerHTML = items
      .map(
        (c) => `
        <div class="conv-item ${c.session_id === activeSid ? "active" : ""}" data-sid="${escapeHtml(c.session_id)}">
          <div class="conv-title">${escapeHtml(c.title || "New chat")}</div>
          <div class="conv-preview">${escapeHtml(c.last_message || "…")}</div>
          <div class="conv-meta">
            <span>${escapeHtml(relTime(c.last_message_at || c.updated_at))}</span>
            <span>${c.message_count || 0} msg</span>
          </div>
          <button class="conv-delete" data-del="${escapeHtml(c.session_id)}" title="Delete">
            <i data-lucide="trash-2" style="width:0.85rem;height:0.85rem"></i>
          </button>
        </div>`
      )
      .join("");
    if (window.renderIcons) window.renderIcons();
  }

  if (convSearchEl) {
    convSearchEl.addEventListener("input", (e) => {
      const q = e.target.value.toLowerCase();
      if (!q) {
        renderConversations(conversationsCache);
        return;
      }
      renderConversations(
        conversationsCache.filter(
          (c) =>
            (c.title || "").toLowerCase().includes(q) ||
            (c.last_message || "").toLowerCase().includes(q)
        )
      );
    });
  }

  if (convListEl) {
    convListEl.addEventListener("click", async (e) => {
      const del = e.target.closest("[data-del]");
      if (del) {
        e.stopPropagation();
        const sid = del.dataset.del;
        if (!confirm("Delete this conversation?")) return;
        try {
          const resp = await fetch(endpoints.deleteChat.replace("__SID__", encodeURIComponent(sid)), {
            method: "DELETE",
          });
          const data = await resp.json().catch(() => ({}));
          if (resp.ok) {
            if (data.session_id) activeSid = data.session_id;
            if (activeSidEl) activeSidEl.textContent = activeSid.slice(0, 12) + "…";
            clearMessages();
            await loadConversations();
            await loadHistory();
          }
        } catch {/* ignore */}
        return;
      }
      const item = e.target.closest(".conv-item");
      if (!item) return;
      const sid = item.dataset.sid;
      if (!sid || sid === activeSid) return;
      try {
        const resp = await fetch(endpoints.switchChat.replace("__SID__", encodeURIComponent(sid)), {
          method: "POST",
        });
        if (!resp.ok) return;
        activeSid = sid;
        if (activeSidEl) activeSidEl.textContent = sid.slice(0, 12) + "…";
        clearMessages();
        await loadHistory();
        document.querySelectorAll(".conv-item").forEach((el) =>
          el.classList.toggle("active", el.dataset.sid === sid)
        );
      } catch {/* ignore */}
    });
  }

  async function startNewChat() {
    try {
      const resp = await fetch(endpoints.newChat, { method: "POST" });
      const data = await resp.json();
      if (resp.ok && data.session_id) {
        activeSid = data.session_id;
        if (activeSidEl) activeSidEl.textContent = activeSid.slice(0, 12) + "…";
        if (activeTitle) activeTitle.textContent = "Retriva · AI assistant";
        clearMessages();
        loadConversations();
        inputEl.focus();
      }
    } catch {/* ignore */}
  }

  document.querySelectorAll("#new-chat-btn, #new-chat-btn-2").forEach((b) =>
    b.addEventListener("click", startNewChat)
  );

  const toggleBtn = $("toggle-sidebar-btn");
  if (toggleBtn && sidebarEl) {
    toggleBtn.addEventListener("click", () => sidebarEl.classList.toggle("open"));
  }

  // ───────────────────── input handling ─────────────────────
  function autoresize() {
    inputEl.style.height = "auto";
    inputEl.style.height = Math.min(inputEl.scrollHeight, 200) + "px";
  }
  inputEl.addEventListener("input", autoresize);

  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      formEl.requestSubmit();
    }
  });

  document.addEventListener("keydown", (e) => {
    // Ctrl/Cmd + Shift + O → new chat
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && (e.key === "O" || e.key === "o")) {
      e.preventDefault();
      startNewChat();
    }
  });

  // Delegated click handler — works for cards rendered after page load
  // (e.g. when the user starts a new chat via clearMessages()).
  messagesEl.addEventListener("click", (e) => {
    const btn = e.target.closest(".suggestion-card, .suggestion-btn");
    if (!btn) return;
    const q = btn.dataset.q || "";
    if (!q) return;
    inputEl.value = q;
    autoresize();
    formEl.requestSubmit();
  });

  formEl.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = inputEl.value.trim();
    if (!text) return;
    inputEl.value = "";
    autoresize();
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
          '<span style="color:var(--success)"><i data-lucide="check-circle-2" style="width:.9rem;height:.9rem;vertical-align:-2px"></i> ' +
          escapeHtml(data.filename || file.name) +
          " uploaded — Retriva is indexing it now.</span>";
        if (window.renderIcons) window.renderIcons();
      } catch (err) {
        uploadStatus.textContent = "Upload failed: " + err.message;
      } finally {
        fileInput.value = "";
      }
    });
  }

  // ───────────────────── boot ─────────────────────
  loadConversations();
  loadHistory();
  inputEl.focus();
})();
