(() => {
    const state = {
        sessionId: generateSessionId(),
        isSending: false,
    };

    const healthBadge = document.getElementById("healthBadge");
    const sessionBadge = document.getElementById("sessionBadge");
    const customerIdInput = document.getElementById("customerIdInput");
    const chatMessages = document.getElementById("chatMessages");
    const emptyChatState = document.getElementById("emptyChatState");
    const chatForm = document.getElementById("chatForm");
    const chatInput = document.getElementById("chatInput");
    const sendChatBtn = document.getElementById("sendChatBtn");
    const newConversationBtn = document.getElementById("newConversationBtn");
    const clearChatBtn = document.getElementById("clearChatBtn");
    const quickPromptBtns = document.querySelectorAll(".quick-prompt-btn");

    const kbTab = document.getElementById("kb-tab");
    const uploadForm = document.getElementById("uploadForm");
    const docFileInput = document.getElementById("docFileInput");
    const forceReembedSwitch = document.getElementById("forceReembedSwitch");
    const uploadDocBtn = document.getElementById("uploadDocBtn");
    const uploadStatusAlert = document.getElementById("uploadStatusAlert");
    const syncFolderBtn = document.getElementById("syncFolderBtn");
    const syncStatusAlert = document.getElementById("syncStatusAlert");
    const refreshDocsBtn = document.getElementById("refreshDocsBtn");
    const documentsTableBody = document.getElementById("documentsTableBody");

    function generateSessionId() {
        if (window.crypto && typeof window.crypto.randomUUID === "function") {
            return window.crypto.randomUUID();
        }
        return "session-" + Date.now();
    }

    function updateSessionBadge() {
        sessionBadge.textContent = `Session: ${state.sessionId.slice(0, 8)}`;
    }

    async function checkHealth() {
        try {
            const response = await fetch("/health");
            if (response.ok) {
                healthBadge.className = "badge rounded-pill text-bg-success";
                healthBadge.textContent = "Backend Online";
                return;
            }
        } catch (_err) {
            // Handled below
        }
        healthBadge.className = "badge rounded-pill text-bg-danger";
        healthBadge.textContent = "Backend Offline";
    }

    function appendMessage(role, text) {
        if (emptyChatState) {
            emptyChatState.classList.add("d-none");
        }

        const row = document.createElement("div");
        row.className = `message-row ${role}`;

        const bubble = document.createElement("div");
        bubble.className = "message-bubble shadow-sm";
        bubble.textContent = text;

        row.appendChild(bubble);
        chatMessages.appendChild(row);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return row;
    }

    function appendTypingIndicator() {
        if (emptyChatState) {
            emptyChatState.classList.add("d-none");
        }

        const row = document.createElement("div");
        row.className = "message-row assistant";
        row.id = "typingIndicatorRow";

        const bubble = document.createElement("div");
        bubble.className = "message-bubble shadow-sm text-muted d-flex align-items-center gap-2";

        const spinner = document.createElement("span");
        spinner.className = "spinner-border spinner-border-sm";
        spinner.setAttribute("role", "status");

        const label = document.createElement("span");
        label.textContent = "Finding the best answer...";

        bubble.appendChild(spinner);
        bubble.appendChild(label);
        row.appendChild(bubble);
        chatMessages.appendChild(row);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function removeTypingIndicator() {
        const indicator = document.getElementById("typingIndicatorRow");
        if (indicator) {
            indicator.remove();
        }
    }

    function clearChatMessages() {
        chatMessages.innerHTML = "";
        if (emptyChatState) {
            emptyChatState.classList.remove("d-none");
            chatMessages.appendChild(emptyChatState);
        }
    }

    async function sendMessage(text) {
        const trimmed = text.trim();
        if (!trimmed || state.isSending) {
            return;
        }

        state.isSending = true;
        sendChatBtn.disabled = true;
        chatInput.disabled = true;

        appendMessage("user", trimmed);
        appendTypingIndicator();

        try {
            const customerId = Math.max(1, parseInt(customerIdInput.value || "2", 10));
            const response = await fetch("/api/v1/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: trimmed,
                    session_id: state.sessionId,
                    customer_id: customerId,
                }),
            });

            removeTypingIndicator();

            if (!response.ok) {
                let detail = "Chat request failed.";
                try {
                    const errData = await response.json();
                    detail = errData.detail || detail;
                } catch (_err) {
                    // Use default message
                }
                appendMessage("assistant", `Error (${response.status}): ${detail}`);
                return;
            }

            const data = await response.json();
            appendMessage("assistant", data.response || "No response received.");
        } catch (_err) {
            removeTypingIndicator();
            appendMessage("assistant", "Could not connect to the backend server.");
        } finally {
            state.isSending = false;
            sendChatBtn.disabled = false;
            chatInput.disabled = false;
            chatInput.focus();
        }
    }

    function showAlert(element, variant, message) {
        element.className = `alert alert-${variant} mt-3 mb-0 py-2 small`;
        element.textContent = message;
    }

    async function loadDocuments() {
        try {
            const response = await fetch("/api/v1/documents");
            if (!response.ok) {
                throw new Error("Failed to fetch documents.");
            }
            const data = await response.json();
            const docs = data.documents || [];

            documentsTableBody.innerHTML = "";
            if (docs.length === 0) {
                const tr = document.createElement("tr");
                const td = document.createElement("td");
                td.colSpan = 3;
                td.className = "text-center text-muted py-4";
                td.textContent = "No documents found in rag/documents.";
                tr.appendChild(td);
                documentsTableBody.appendChild(tr);
                return;
            }

            for (const doc of docs) {
                const tr = document.createElement("tr");

                const nameTd = document.createElement("td");
                nameTd.className = "ps-3 fw-medium";
                nameTd.textContent = doc.filename;

                const sizeTd = document.createElement("td");
                sizeTd.className = "text-muted small";
                const kb = ((doc.size_bytes || 0) / 1024).toFixed(2);
                sizeTd.textContent = `${kb} KB`;

                const statusTd = document.createElement("td");
                statusTd.className = "pe-3 text-end";
                const badge = document.createElement("span");
                if (doc.indexed) {
                    badge.className = "badge text-bg-success";
                    badge.textContent = "Indexed";
                } else {
                    badge.className = "badge text-bg-warning";
                    badge.textContent = "Not Indexed";
                }
                statusTd.appendChild(badge);

                tr.appendChild(nameTd);
                tr.appendChild(sizeTd);
                tr.appendChild(statusTd);
                documentsTableBody.appendChild(tr);
            }
        } catch (_err) {
            documentsTableBody.innerHTML = `
                <tr>
                    <td colspan="3" class="text-center text-danger py-4">
                        Could not load documents.
                    </td>
                </tr>
            `;
        }
    }

    chatForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const text = chatInput.value;
        chatInput.value = "";
        sendMessage(text);
    });

    quickPromptBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
            const prompt = btn.getAttribute("data-prompt") || "";
            sendMessage(prompt);
        });
    });

    newConversationBtn.addEventListener("click", () => {
        state.sessionId = generateSessionId();
        updateSessionBadge();
        clearChatMessages();
    });

    clearChatBtn.addEventListener("click", () => {
        clearChatMessages();
    });

    uploadForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const file = docFileInput.files && docFileInput.files[0];
        if (!file) {
            showAlert(uploadStatusAlert, "warning", "Please choose a .txt or .md file.");
            return;
        }

        uploadDocBtn.disabled = true;
        uploadStatusAlert.className = "d-none";

        try {
            const formData = new FormData();
            formData.append("file", file);
            const force = forceReembedSwitch.checked ? "true" : "false";

            const response = await fetch(`/api/v1/documents/upload?force=${force}`, {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showAlert(uploadStatusAlert, "danger", data.detail || "Upload failed.");
                return;
            }

            if (data.status === "indexed") {
                showAlert(
                    uploadStatusAlert,
                    "success",
                    `Embedded ${data.source} (${data.chunks_indexed} chunks indexed).`
                );
            } else {
                showAlert(
                    uploadStatusAlert,
                    "info",
                    `${data.source} is already indexed — embedding model was not called.`
                );
            }

            docFileInput.value = "";
            await loadDocuments();
        } catch (_err) {
            showAlert(uploadStatusAlert, "danger", "Could not upload document.");
        } finally {
            uploadDocBtn.disabled = false;
        }
    });

    syncFolderBtn.addEventListener("click", async () => {
        syncFolderBtn.disabled = true;
        syncStatusAlert.className = "d-none";

        try {
            const response = await fetch("/api/v1/documents/sync", { method: "POST" });
            const data = await response.json();

            if (!response.ok) {
                showAlert(syncStatusAlert, "danger", data.detail || "Sync failed.");
                return;
            }

            const results = data.results || [];
            const indexed = results.filter((item) => item.status === "indexed");
            if (indexed.length > 0) {
                const totalChunks = indexed.reduce((sum, item) => sum + (item.chunks_indexed || 0), 0);
                showAlert(
                    syncStatusAlert,
                    "success",
                    `Indexed ${indexed.length} new/updated file(s) (${totalChunks} chunks).`
                );
            } else {
                showAlert(
                    syncStatusAlert,
                    "info",
                    "All files are already indexed. No embeddings needed."
                );
            }

            await loadDocuments();
        } catch (_err) {
            showAlert(syncStatusAlert, "danger", "Could not sync documents folder.");
        } finally {
            syncFolderBtn.disabled = false;
        }
    });

    refreshDocsBtn.addEventListener("click", loadDocuments);
    kbTab.addEventListener("shown.bs.tab", loadDocuments);

    updateSessionBadge();
    checkHealth();
    setInterval(checkHealth, 15000);
})();
