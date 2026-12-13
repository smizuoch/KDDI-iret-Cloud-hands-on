const chatLog = document.getElementById("chat-log");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const chatReset = document.getElementById("chat-reset");

function appendMessage(role, text) {
  const wrapper = document.createElement("div");
  wrapper.className = `chat-message ${role}`;

  const roleLabel = document.createElement("span");
  roleLabel.className = "role";
  roleLabel.textContent = role === "user" ? "あなた" : "コンシェルジュ";

  const body = document.createElement("div");
  body.textContent = text;

  wrapper.appendChild(roleLabel);
  wrapper.appendChild(body);
  chatLog.appendChild(wrapper);
  chatLog.scrollTop = chatLog.scrollHeight;
}

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = chatInput.value.trim();
  if (!message) return;

  appendMessage("user", message);
  chatInput.value = "";
  chatInput.disabled = true;

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const data = await res.json();
    if (res.ok) {
      appendMessage("assistant", data.reply);
    } else {
      appendMessage("assistant", `エラーが発生しました: ${data.error || res.status}`);
    }
  } catch (err) {
    appendMessage("assistant", `通信エラーが発生しました: ${err}`);
  } finally {
    chatInput.disabled = false;
    chatInput.focus();
  }
});

chatReset.addEventListener("click", async () => {
  await fetch("/api/chat/reset", { method: "POST" });
  chatLog.innerHTML = "";
});
