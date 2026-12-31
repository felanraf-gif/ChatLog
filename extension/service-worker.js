chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type !== "save-conversation") return;
  if (!sender.url || !/^https:\/\/chatgpt\.com\//.test(sender.url)) {
    sendResponse({ok: false, error: "dozwolone tylko na chatgpt.com"});
    return;
  }
  const conversation = message.conversation;
  if (!conversation || !Array.isArray(conversation.messages) || conversation.messages.length > 5000) {
    sendResponse({ok: false, error: "niepoprawna rozmowa"});
    return;
  }
  chrome.storage.local.get("receiverToken").then(async ({receiverToken}) => {
    if (!receiverToken) throw new Error("ustaw token w opcjach rozszerzenia");
    const response = await fetch("http://127.0.0.1:8765/api/conversations", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-ChatLog-Token": receiverToken},
      body: JSON.stringify(conversation)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
    return result;
  }).then(result => sendResponse({ok: true, id: result.id}))
    .catch(error => sendResponse({ok: false, error: error.message}));
  return true;
});

chrome.runtime.onInstalled.addListener(() => chrome.runtime.openOptionsPage());
