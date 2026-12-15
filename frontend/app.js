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
    const suggestionRow = document.getElementById("suggestionRow");
    const languageSelect = document.getElementById("languageSelect");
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
        renderSuggestions("");
    }

    const PLACEHOLDERS = {
        en: "Ask a question or describe your issue...",
        es: "Escribe tu pregunta...",
        hi: "अपना सवाल लिखें...",
        fr: "Posez votre question...",
    };

    function updateComposer() {
        const hasText = chatInput.value.trim().length > 0;
        sendChatBtn.disabled = state.isSending || !hasText;
        chatInput.disabled = state.isSending;
        if (languageSelect) {
            chatInput.placeholder = PLACEHOLDERS[languageSelect.value] || PLACEHOLDERS.en;
        }
    }

    function suggestionsFor(text) {
        const lower = (text || "").toLowerCase();
        if (lower.includes("refund")) {
            return [
                "What is the refund window?",
                "Help me create a support ticket about my refund.",
            ];
        }
        if (lower.includes("order") || lower.includes("ord")) {
            return [
                "Is this order eligible for a refund?",
                "Help me create a support ticket for this order.",
            ];
        }
        if (lower.includes("ticket")) {
            return [
                "Where is my order ORD1001?",
                "What is the refund policy?",
            ];
        }
        return [
            "Where is my order ORD1001?",
            "What is the refund policy?",
            "Help me create a support ticket.",
        ];
    }

    function renderSuggestions(text) {
        if (!suggestionRow) {
            return;
        }
        suggestionRow.innerHTML = "";
        suggestionsFor(text).forEach((prompt) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "suggestion-chip";
            button.textContent = prompt;
            button.addEventListener("click", () => sendMessage(prompt));
            suggestionRow.appendChild(button);
        });
    }

    function openChatAndAsk(prompt) {
        const chatTab = document.getElementById("chat-tab");
        if (chatTab && window.bootstrap) {
            window.bootstrap.Tab.getOrCreateInstance(chatTab).show();
        }
        sendMessage(prompt);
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
            const language = languageSelect ? languageSelect.value : "en";
            const response = await fetch("/api/v1/chat/stream", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: trimmed,
                    session_id: state.sessionId,
                    customer_id: customerId,
                    language,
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

            const row = appendMessage("assistant", "");
            const bubble = row.querySelector(".message-bubble");
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";
            let sources = [];

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                buffer += decoder.decode(value, { stream: true });
                const parts = buffer.split("\n\n");
                buffer = parts.pop() || "";
                for (const part of parts) {
                    const line = part.trim();
                    if (!line.startsWith("data:")) continue;
                    const payload = JSON.parse(line.slice(5).trim());
                    if (payload.chunk) {
                        bubble.textContent += payload.chunk;
                        chatMessages.scrollTop = chatMessages.scrollHeight;
                    }
                    if (payload.done && Array.isArray(payload.sources)) {
                        sources = payload.sources;
                    }
                }
            }

            if (sources.length > 0) {
                const srcWrap = document.createElement("div");
                srcWrap.className = "mt-2 d-flex flex-wrap gap-1";
                sources.forEach((src) => {
                    const badge = document.createElement("span");
                    badge.className = "badge text-bg-light border text-secondary";
                    badge.textContent = `Source: ${src}`;
                    srcWrap.appendChild(badge);
                });
                bubble.appendChild(srcWrap);
            }
            renderSuggestions(bubble.textContent);
        } catch (_err) {
            removeTypingIndicator();
            appendMessage("assistant", "Could not connect to the backend server.");
        } finally {
            state.isSending = false;
            updateComposer();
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
                td.colSpan = 4;
                td.className = "text-center text-muted py-4";
                td.textContent = "No documents found in rag/documents.";
                tr.appendChild(td);
                documentsTableBody.appendChild(tr);
                return;
            }

            for (const doc of docs) {
                const tr = document.createElement("tr");

                const nameTd = document.createElement("td");
                nameTd.className = "ps-3";
                const nameBtn = document.createElement("button");
                nameBtn.type = "button";
                nameBtn.className = "doc-name-btn";
                nameBtn.textContent = doc.filename;
                nameBtn.title = `Edit ${doc.filename}`;
                nameBtn.addEventListener("click", () => editBtn.click());
                nameTd.appendChild(nameBtn);

                const sizeTd = document.createElement("td");
                sizeTd.className = "text-muted small";
                const kb = ((doc.size_bytes || 0) / 1024).toFixed(2);
                sizeTd.textContent = `${kb} KB`;

                const statusTd = document.createElement("td");
                statusTd.className = "text-end";
                const badge = document.createElement("span");
                if (doc.indexed) {
                    badge.className = "badge text-bg-success";
                    badge.textContent = "Indexed";
                } else {
                    badge.className = "badge text-bg-warning";
                    badge.textContent = "Not Indexed";
                }
                statusTd.appendChild(badge);

                const actionTd = document.createElement("td");
                actionTd.className = "pe-3 text-end text-nowrap";
                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "btn btn-outline-primary btn-sm me-1";
                editBtn.innerHTML = '<i class="bi bi-pencil"></i>';
                editBtn.title = `Edit ${doc.filename}`;
                editBtn.addEventListener("click", async () => {
                    try {
                        const res = await fetch(`/api/v1/documents/${encodeURIComponent(doc.filename)}`);
                        if (!res.ok) {
                            const errData = await res.json().catch(() => ({}));
                            showAlert(syncStatusAlert, "danger", errData.detail || "Could not load document.");
                            return;
                        }
                        const data = await res.json();
                        document.getElementById("editDocFilename").textContent = data.filename;
                        document.getElementById("editDocContent").value = data.content || "";
                        const modalEl = document.getElementById("editDocModal");
                        const modal = window.bootstrap?.Modal.getOrCreateInstance(modalEl);
                        if (modal) modal.show();
                    } catch (_err) {
                        showAlert(syncStatusAlert, "danger", "Could not load document for editing.");
                    }
                });
                actionTd.appendChild(editBtn);

                const deleteBtn = document.createElement("button");
                deleteBtn.type = "button";
                deleteBtn.className = "btn btn-outline-danger btn-sm";
                deleteBtn.innerHTML = '<i class="bi bi-trash"></i>';
                deleteBtn.title = `Delete ${doc.filename} from Qdrant`;
                deleteBtn.addEventListener("click", async () => {
                    deleteBtn.disabled = true;
                    try {
                        const delRes = await fetch(
                            `/api/v1/documents/${encodeURIComponent(doc.filename)}`,
                            { method: "DELETE" }
                        );
                        if (!delRes.ok) {
                            const errData = await delRes.json().catch(() => ({}));
                            showAlert(syncStatusAlert, "danger", errData.detail || "Delete failed.");
                            return;
                        }
                        showAlert(syncStatusAlert, "success", `Deleted ${doc.filename} from Qdrant.`);
                        await loadDocuments();
                    } catch (_err) {
                        showAlert(syncStatusAlert, "danger", "Could not delete document.");
                    } finally {
                        deleteBtn.disabled = false;
                    }
                });
                actionTd.appendChild(deleteBtn);

                tr.appendChild(nameTd);
                tr.appendChild(sizeTd);
                tr.appendChild(statusTd);
                tr.appendChild(actionTd);
                documentsTableBody.appendChild(tr);
            }
        } catch (_err) {
            documentsTableBody.innerHTML = `
                <tr>
                    <td colspan="4" class="text-center text-danger py-4">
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
        updateComposer();
        sendMessage(text);
    });

    chatInput.addEventListener("input", updateComposer);
    if (languageSelect) {
        languageSelect.addEventListener("change", updateComposer);
    }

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

    customerIdInput.addEventListener("change", () => {
        clearChatMessages();
        const ordersPane = document.getElementById("orders-pane");
        if (ordersPane && ordersPane.classList.contains("active")) {
            loadOrdersAndTickets();
        }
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

    const editDocForm = document.getElementById("editDocForm");
    if (editDocForm) {
        editDocForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const filename = document.getElementById("editDocFilename").textContent.trim();
            const content = document.getElementById("editDocContent").value;
            const saveBtn = document.getElementById("saveDocBtn");
            saveBtn.disabled = true;
            try {
                const res = await fetch(`/api/v1/documents/${encodeURIComponent(filename)}`, {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ content }),
                });
                const data = await res.json().catch(() => ({}));
                if (!res.ok) {
                    showAlert(syncStatusAlert, "danger", data.detail || "Update failed.");
                    return;
                }
                const modalEl = document.getElementById("editDocModal");
                const modal = window.bootstrap?.Modal.getInstance(modalEl);
                if (modal) modal.hide();
                showAlert(syncStatusAlert, "success", `Updated and re-embedded ${filename}.`);
                await loadDocuments();
            } catch (_err) {
                showAlert(syncStatusAlert, "danger", "Could not update document.");
            } finally {
                saveBtn.disabled = false;
            }
        });
    }

    updateSessionBadge();
    updateComposer();
    renderSuggestions("");
    checkHealth();
    setInterval(checkHealth, 15000);

    // ---- Escalate to Human ----
    const escalateBtn = document.getElementById("escalateBtn");
    if (escalateBtn) {
        escalateBtn.addEventListener("click", async () => {
            const customerId = Math.max(1, parseInt(customerIdInput.value || "2", 10));
            escalateBtn.disabled = true;
            try {
                const res = await fetch("/api/v1/chat/escalate", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        session_id: state.sessionId,
                        customer_id: customerId,
                        reason: "Customer requested human agent from chat UI",
                    }),
                });
                const data = await res.json().catch(() => ({}));
                appendMessage(
                    "assistant",
                    res.ok
                        ? data.message || "Escalated to a human agent."
                        : data.detail || "Could not escalate to a human agent."
                );
            } catch (_err) {
                appendMessage("assistant", "Could not connect to escalate to a human agent.");
            } finally {
                escalateBtn.disabled = false;
            }
        });
    }

    // ---- Orders & Tickets Dashboard ----
    const ordersTab = document.getElementById("orders-tab");
    const refreshOrdersTicketsBtn = document.getElementById("refreshOrdersTicketsBtn");
    const ordersTableBody = document.getElementById("ordersTableBody");
    const ticketsTableBody = document.getElementById("ticketsTableBody");

    async function loadOrdersAndTickets() {
        const customerId = Math.max(1, parseInt(customerIdInput.value || "2", 10));
        try {
            const [ordersRes, ticketsRes] = await Promise.all([
                fetch(`/api/v1/customer/${customerId}/orders`),
                fetch(`/api/v1/customer/${customerId}/tickets`),
            ]);
            const ordersData = await ordersRes.json().catch(() => ({ orders: [] }));
            const ticketsData = await ticketsRes.json().catch(() => ({ tickets: [] }));

            const orders = ordersData.orders || [];
            ordersTableBody.innerHTML = "";
            if (!orders.length) {
                ordersTableBody.innerHTML =
                    '<tr><td colspan="3" class="text-center text-muted py-4">No orders found. Click a row after orders load to ask about it.</td></tr>';
            } else {
                orders.forEach((order) => {
                    const tr = document.createElement("tr");
                    tr.className = "clickable-row";
                    tr.title = `Ask about ${order.order_id}`;
                    const idCell = document.createElement("td");
                    idCell.className = "ps-3 fw-medium";
                    idCell.textContent = order.order_id;
                    const statusCell = document.createElement("td");
                    const statusBadge = document.createElement("span");
                    statusBadge.className = "badge text-bg-info";
                    statusBadge.textContent = order.status || "";
                    statusCell.appendChild(statusBadge);
                    const totalCell = document.createElement("td");
                    totalCell.className = "pe-3 text-end";
                    totalCell.textContent = order.total_amount == null ? "" : `$${order.total_amount}`;
                    tr.append(idCell, statusCell, totalCell);
                    tr.addEventListener("click", () => {
                        openChatAndAsk(`Where is my order ${order.order_id}?`);
                    });
                    ordersTableBody.appendChild(tr);
                });
            }

            const tickets = ticketsData.tickets || [];
            ticketsTableBody.innerHTML = "";
            if (!tickets.length) {
                ticketsTableBody.innerHTML =
                    '<tr><td colspan="3" class="text-center text-muted py-4">No tickets found.</td></tr>';
            } else {
                tickets.forEach((ticket) => {
                    const tr = document.createElement("tr");
                    tr.className = "clickable-row";
                    tr.title = `Ask about ticket #${ticket.ticket_id}`;
                    const idCell = document.createElement("td");
                    idCell.className = "ps-3 fw-medium";
                    idCell.textContent = `#${ticket.ticket_id}`;
                    const summaryCell = document.createElement("td");
                    summaryCell.textContent = ticket.issue_summary || "";
                    const statusCell = document.createElement("td");
                    statusCell.className = "pe-3 text-end";
                    const badge = document.createElement("span");
                    badge.className = "badge text-bg-secondary";
                    badge.textContent = `${ticket.priority || ""} / ${ticket.status || ""}`;
                    statusCell.appendChild(badge);
                    tr.append(idCell, summaryCell, statusCell);
                    tr.addEventListener("click", () => {
                        openChatAndAsk(
                            `What is the status of support ticket ${ticket.ticket_id}?`
                        );
                    });
                    ticketsTableBody.appendChild(tr);
                });
            }
        } catch (_err) {
            ordersTableBody.innerHTML =
                '<tr><td colspan="3" class="text-center text-danger py-4">Could not load orders.</td></tr>';
            ticketsTableBody.innerHTML =
                '<tr><td colspan="3" class="text-center text-danger py-4">Could not load tickets.</td></tr>';
        }
    }

    if (ordersTab) ordersTab.addEventListener("shown.bs.tab", loadOrdersAndTickets);
    if (refreshOrdersTicketsBtn) refreshOrdersTicketsBtn.addEventListener("click", loadOrdersAndTickets);

    // ---- Guardrail Audit Log ----
    const auditTab = document.getElementById("audit-tab");
    const refreshAuditBtn = document.getElementById("refreshAuditBtn");
    const auditTableBody = document.getElementById("auditTableBody");

    async function loadAuditLog() {
        try {
            const res = await fetch("/api/v1/guardrails/audit");
            const data = await res.json().catch(() => ({ events: [] }));
            const events = data.events || [];
            auditTableBody.innerHTML = events.length
                ? events
                      .map(
                          (ev) =>
                              `<tr><td class="ps-3 text-muted">${ev.timestamp}</td><td><span class="badge text-bg-danger">${ev.event_type}</span></td><td>${ev.category}</td><td class="pe-3">${ev.detail}</td></tr>`
                      )
                      .join("")
                : '<tr><td colspan="4" class="text-center text-muted py-4">No guardrail events recorded yet.</td></tr>';
        } catch (_err) {
            auditTableBody.innerHTML =
                '<tr><td colspan="4" class="text-center text-danger py-4">Could not load audit log.</td></tr>';
        }
    }

    if (auditTab) auditTab.addEventListener("shown.bs.tab", loadAuditLog);
    if (refreshAuditBtn) refreshAuditBtn.addEventListener("click", loadAuditLog);
})();
