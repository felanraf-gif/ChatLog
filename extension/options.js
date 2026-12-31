const tokenField = document.querySelector("#token");
const autoSaveField = document.querySelector("#auto-save");
const status = document.querySelector("#status");
chrome.storage.local.get({receiverToken: "", autoSave: true}).then(({receiverToken, autoSave}) => {
  tokenField.value = receiverToken || "";
  autoSaveField.checked = autoSave;
});
document.querySelector("#save").addEventListener("click", async () => {
  const receiverToken = tokenField.value.trim();
  if (receiverToken.length < 24) {
    status.textContent = "Token musi mieć co najmniej 24 znaki.";
    return;
  }
  await chrome.storage.local.set({receiverToken, autoSave: autoSaveField.checked});
  status.textContent = "Ustawienia zapisane lokalnie.";
});
