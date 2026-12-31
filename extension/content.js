(() => {
  if (document.getElementById("chatlog-save-button")) return;
  let lastSnapshot = "";
  let saveTimer;
  function collectMessages() {
    const marked = [...document.querySelectorAll("[data-message-author-role]")].map(node => ({
      role: node.getAttribute("data-message-author-role"),
      content: node.innerText.trim()
    })).filter(message => message.content);
    if (marked.length) return marked;

    const root = document.body || document.documentElement;
    const roleLabels = /^(you said|your message|twoja wiadomość|chatgpt said|chatgpt powiedział)\s*:?\s*$/i;
    const headings = [...root.querySelectorAll("h1,h2,h3,h4,h5,h6,[role='heading']")]
      .filter(node => roleLabels.test(node.innerText.trim()));
    const semanticMessages = headings.map(heading => {
      let candidate = heading.parentElement;
      let bestText = "";
      while (candidate && candidate !== root) {
        const nestedLabels = [...candidate.querySelectorAll("h1,h2,h3,h4,h5,h6,[role='heading']")]
          .filter(node => roleLabels.test(node.innerText.trim()));
        if (nestedLabels.length > 1) break;
        const clone = candidate.cloneNode(true);
        clone.querySelectorAll("button, svg, [aria-hidden='true']").forEach(node => node.remove());
        const text = clone.innerText.trim();
        if (text.length > heading.innerText.trim().length) bestText = text;
        candidate = candidate.parentElement;
      }
      const label = heading.innerText.trim();
      const role = /^(you said|your message|twoja wiadomość)/i.test(label) ? "user" : "assistant";
      const content = bestText.replace(label, "").trim();
      return {role, content};
    }).filter(message => message.content);
    if (semanticMessages.length) return semanticMessages;

    const turns = [...new Set(root.querySelectorAll(
      '[data-testid*="conversation-turn"], [data-message-id], article'
    ))];
    return turns.map((turn, index) => {
      const markedNode = turn.matches("[data-message-author-role]")
        ? turn : turn.querySelector("[data-message-author-role]");
      const clone = (markedNode || turn).cloneNode(true);
      clone.querySelectorAll("button, svg, [aria-hidden='true']").forEach(node => node.remove());
      let content = clone.innerText.trim();
      const heading = content.split("\n", 1)[0];
      let role = markedNode?.getAttribute("data-message-author-role");
      if (!role && /^(you said|your message|twoja wiadomość)\b/i.test(heading)) role = "user";
      if (!role && /^(chatgpt said|chatgpt powiedział)\b/i.test(heading)) role = "assistant";
      if (!role) role = index % 2 === 0 ? "user" : "assistant";
      content = content.replace(/^(you said|your message|twoja wiadomość|chatgpt said|chatgpt powiedział)\s*:?\s*/i, "");
      return {role, content};
    }).filter(message => message.content);
  }
  const button = document.createElement("button");
  button.id = "chatlog-save-button";
  button.type = "button";
  button.textContent = "Zapisz w ChatLog";
  button.title = "ChatLog 0.1.3";
  Object.assign(button.style, {
    position: "fixed", right: "20px", bottom: "20px", zIndex: "2147483647",
    padding: "10px 14px", border: "0", borderRadius: "8px", cursor: "pointer",
    color: "white", background: "#176b48", font: "14px system-ui, sans-serif",
    boxShadow: "0 2px 10px #0004"
  });
  async function saveConversation(showStatus = true) {
    const messages = collectMessages();
    if (!messages.length) {
      const diagnostics = [
        `role=${document.querySelectorAll("[data-message-author-role]").length}`,
        `heading=${document.querySelectorAll("h1,h2,h3,h4,h5,h6,[role='heading']").length}`,
        `turn=${document.querySelectorAll('[data-testid*="conversation-turn"], [data-message-id], article').length}`
      ].join(" ");
      if (showStatus) button.textContent = `Nie znaleziono (${diagnostics})`;
      return false;
    }
    const conversation = {
      id: location.pathname.match(/\/c\/([\w-]+)/)?.[1] || "",
      title: document.title.replace(/\s*[-|].*$/, "").trim() || "Rozmowa ChatGPT",
      url: location.href,
      messages
    };
    const snapshot = JSON.stringify(conversation);
    if (snapshot === lastSnapshot) {
      if (showStatus) {
        button.textContent = "Już zapisano ✓";
        setTimeout(() => { button.textContent = "Zapisz w ChatLog"; }, 4000);
      }
      return true;
    }
    if (showStatus) {
      button.disabled = true;
      button.textContent = "Zapisuję…";
    }
    try {
      const result = await chrome.runtime.sendMessage({type: "save-conversation", conversation});
      if (!result?.ok) throw new Error(result?.error || "brak odpowiedzi");
      lastSnapshot = snapshot;
      if (showStatus) button.textContent = "Zapisano ✓";
      return true;
    } catch (error) {
      if (showStatus) button.textContent = `Błąd: ${error.message}`;
      return false;
    } finally {
      if (showStatus) {
        button.disabled = false;
        setTimeout(() => { button.textContent = "Zapisz w ChatLog"; }, 4000);
      }
    }
  }
  button.addEventListener("click", () => saveConversation(true));
  document.documentElement.append(button);
  chrome.storage.local.get({autoSave: true}).then(({autoSave}) => {
    if (!autoSave) return;
    const schedule = () => {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(() => saveConversation(false), 1800);
    };
    new MutationObserver(schedule).observe(document.body, {subtree: true, childList: true, characterData: true});
    schedule();
  });
})();
