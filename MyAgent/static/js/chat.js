// static/js/chat.js
let currentSessionId = null;
const knowledgeStorageKey = "use_knowledge";

function syncKnowledgeModeBadge() {
    const badge = document.getElementById("knowledge-mode-badge");
    if (!badge) return;
    const enabled = localStorage.getItem(knowledgeStorageKey) !== "false";
    badge.textContent = `知识库: ${enabled ? "开" : "关"}`;
    badge.className = enabled
        ? "text-xs px-3 py-1 rounded-full bg-blue-100 text-blue-700"
        : "text-xs px-3 py-1 rounded-full bg-slate-200 text-slate-700";
}

function appendMessage(role, text, images = []) {
    const chatContainer = document.getElementById("chat-container");
    const greeting = document.getElementById("chat-greeting");
    if (greeting) greeting.remove();

    const div = document.createElement("div");
    if (role === "user") {
        div.className = "flex flex-col items-end gap-2 max-w-[85%] ml-auto";
        let imgHtml = "";
        if (images && images.length > 0) {
            imgHtml = `<div class="flex gap-2 mt-2 flex-wrap justify-end">`;
            images.forEach((img) => {
                imgHtml += `
                    <img src="data:image/jpeg;base64,${img}"
                        class="w-20 h-20 object-cover rounded-lg cursor-pointer border border-outline-variant/20 hover:scale-105 transition-transform"
                        onclick="window.previewImage('data:image/jpeg;base64,${img}')">`;
            });
            imgHtml += `</div>`;
        }
        div.innerHTML = `
            <div class="bg-primary text-on-primary px-5 py-4 rounded-2xl rounded-tr-sm shadow-sm text-sm">${text}</div>
            ${imgHtml}`;
    } else {
        div.className = "flex flex-col items-start gap-4 max-w-[90%]";
        div.innerHTML = `
            <div class="flex items-center gap-3"><div class="w-6 h-6 bg-tertiary rounded flex items-center justify-center text-[10px] text-white font-bold">EI</div></div>
            <div class="bg-surface-container-lowest border border-outline-variant/10 p-6 rounded-2xl rounded-tl-sm space-y-4 w-full">
                <details class="thought-block hidden bg-slate-100 p-3 rounded-lg">
                    <summary class="text-[10px] text-tertiary font-bold uppercase tracking-widest flex items-center gap-2">
                        <span class="material-symbols-outlined text-sm">psychology</span> 思考过程 (点击展开)
                    </summary>
                    <div class="thought-text text-xs text-on-surface-variant mt-2 whitespace-pre-wrap"></div>
                </details>
                <div class="ai-content text-on-surface leading-relaxed text-sm whitespace-pre-wrap"></div>
            </div>`;
    }
    chatContainer.appendChild(div);
    chatContainer.scrollTop = chatContainer.scrollHeight;
    return div;
}

async function loadSession(id) {
    currentSessionId = id;
    const chatContainer = document.getElementById("chat-container");

    try {
        const res = await fetch(`/chat/messages/${id}`);
        const result = await res.json();
        chatContainer.innerHTML = "";

        if (result.data && result.data.length > 0) {
            result.data.forEach((msg) => {
                appendMessage(msg.role, msg.content, msg.images || []);
            });
        }

        chatContainer.scrollTop = chatContainer.scrollHeight;
    } catch (err) {
        console.error("加载会话失败:", err);
    }
}

async function deleteSession(id, el) {
    if (!confirm("确定删除此记录吗？")) return;
    await fetch(`/chat/sessions/${id}`, { method: "DELETE" });
    el.parentElement.remove();
    if (currentSessionId === id) window.location.href = "/";
}

function updateSidebarTemporarily(title) {
    const list = document.getElementById("history-list");
    if (!list) return;
    const div = document.createElement("div");
    div.className = "group flex items-center justify-between px-4 py-2 hover:bg-surface-container-high rounded-lg cursor-pointer";
    div.innerHTML = `<span class="truncate flex-1">${title}...</span>`;
    list.prepend(div);
}

window.loadSession = loadSession;
window.deleteSession = deleteSession;

document.addEventListener("DOMContentLoaded", () => {
    syncKnowledgeModeBadge();
    const sendBtn = document.getElementById("send-btn");
    const textarea = document.getElementById("chat-input");
    const chatContainer = document.getElementById("chat-container");

    if (sendBtn) {
        sendBtn.onclick = async () => {
            const query = textarea.value.trim();
            const files = window.ChatFileHandler.getFiles();
            if (!query && files.length === 0) return;

            const localImagesB64 = [];
            const uploadPromises = [];

            for (const file of files) {
                if (file.type.startsWith("image/")) {
                    uploadPromises.push(
                        new Promise((resolve) => {
                            const reader = new FileReader();
                            reader.onload = (e) => {
                                localImagesB64.push(e.target.result.split(",")[1]);
                                resolve();
                            };
                            reader.readAsDataURL(file);
                        })
                    );
                }
            }

            await Promise.all(uploadPromises);
            appendMessage("user", query, localImagesB64);

            if (!currentSessionId) {
                updateSidebarTemporarily(query ? query.substring(0, 15) : "新图片对话");
            }

            const formData = new FormData();
            formData.append("query", query);
            formData.append("session_id", currentSessionId);
            formData.append("use_knowledge", localStorage.getItem(knowledgeStorageKey) !== "false");
            formData.append("use_memory", localStorage.getItem("use_memory") !== "false");
            for (let i = 0; i < files.length; i++) {
                formData.append("files", files[i]);
            }

            textarea.value = "";
            textarea.placeholder = "输入你的问题";

            const aiMsgDiv = appendMessage("ai", "");
            const contentDiv = aiMsgDiv.querySelector(".ai-content");
            const thoughtPicker = aiMsgDiv.querySelector("details");

            try {
                const response = await fetch("/agent/chat", { method: "POST", body: formData });
                const reader = response.body.getReader();
                const decoder = new TextDecoder();

                while (true) {
                    const { value, done } = await reader.read();
                    if (done) break;

                    const chunk = decoder.decode(value);
                    const lines = chunk.split("\n");
                    let currentEvent = "";

                    lines.forEach((line) => {
                        if (line.startsWith("event:")) currentEvent = line.replace("event: ", "").trim();
                        if (line.startsWith("data:")) {
                            const data = JSON.parse(line.replace("data: ", "").trim());
                            if (currentEvent === "session_id") {
                                currentSessionId = data;
                            } else if (currentEvent === "agent_thought" || currentEvent === "agent_action") {
                                thoughtPicker.classList.remove("hidden");
                                aiMsgDiv.querySelector(".thought-text").innerText += data + "\n";
                            } else if (currentEvent === "agent_message") {
                                contentDiv.innerText += data;
                            }
                        }
                    });
                    chatContainer.scrollTop = chatContainer.scrollHeight;
                }
            } catch (err) {
                console.error("流读取失败", err);
                contentDiv.innerText = "发送失败，请检查网络";
            } finally {
                window.ChatFileHandler.clear();
            }
        };
    }

    window.previewImage = function (src) {
        let overlay = document.getElementById("image-overlay");
        if (!overlay) {
            overlay = document.createElement("div");
            overlay.id = "image-overlay";
            overlay.className = "fixed inset-0 bg-black/90 z-[100] hidden flex items-center justify-center cursor-zoom-out";
            overlay.innerHTML = `<img src="" class="max-w-[90%] max-h-[90%] object-contain">`;
            overlay.onclick = () => overlay.classList.add("hidden");
            document.body.appendChild(overlay);
        }
        overlay.querySelector("img").src = src;
        overlay.classList.remove("hidden");
    };
});
