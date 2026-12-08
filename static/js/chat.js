
document.addEventListener("DOMContentLoaded", () => {

    const chatForm = document.getElementById("chat-form");
    const messageInput = document.getElementById("message-input");
    const sendButton = document.getElementById("send-button");
    const messageArea = document.getElementById("message-area");
    const emptyState = document.getElementById("empty-state");
    const conversationTitle = document.getElementById("conversation-title");

    const csrfToken = document
        .querySelector('meta[name="csrf-token"]')
        .getAttribute("content");

    const clearChatButton = document.getElementById(
    "clear-chat-button");

    // =====================================
    // HELPER: MEMBUAT ELEMENT
    // =====================================

    function createElement(tag, className, text = "") {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text) {
            element.textContent = text;
        }

        return element;
    }


    // =====================================
    // MENAMBAHKAN PESAN PENGGUNA
    // =====================================

    function addUserMessage(message) {

        const messageElement = createElement(
            "div",
            "message-user",
            message
        );

        messageArea.appendChild(messageElement);

        scrollToBottom();
    }


    // =====================================
    // MENAMBAHKAN PESAN BOT
    // =====================================

    function addBotMessage(
        answer,
        sources = [],
        messageId = null,
        campusLinks = []
    ) {

        const botCard = createElement(
            "div",
            "message-bot"
        );

        // Header bot
        const heading = createElement(
            "div",
            "bot-heading"
        );

        const avatar = createElement(
            "div",
            "bot-avatar",
            "e"
        );

        const headingText = createElement(
            "strong",
            "",
            "Jawaban dari Knowledge Base"
        );

        heading.appendChild(avatar);
        heading.appendChild(headingText);

        // Isi jawaban
        const answerElement = createElement(
            "div",
            "bot-answer",
            answer
        );

        botCard.appendChild(heading);
        botCard.appendChild(answerElement);


        // =================================
        // SUMBER INFORMASI
        // =================================

        if (sources.length > 0) {

            const sourceSection = createElement(
                "div",
                "source-section"
            );

            const sourceHeading = createElement(
                "div",
                "source-heading",
                "Sumber informasi"
            );

            const sourceList = createElement(
                "div",
                "source-list"
            );

            sources.forEach(source => {

                const sourceCard = createElement(
                    "div",
                    "source-card"
                );

                const title = createElement(
                    "strong",
                    "",
                    source.title || "Dokumen sumber"
                );

                sourceCard.appendChild(title);

                const details = [];

                if (source.page_number) {
                    details.push(
                        `Halaman ${source.page_number}`
                    );
                }

                if (source.section_name) {
                    details.push(source.section_name);
                }

                if (source.source_type) {
                    details.push(
                        source.source_type.toUpperCase()
                    );
                }

                if (details.length > 0) {
                    const description = createElement(
                        "span",
                        "",
                        details.join(" · ")
                    );

                    sourceCard.appendChild(description);
                }

                // Tampilkan tautan hanya jika URL valid HTTP/HTTPS.
                if (source.source_url) {
                    try {
                        const url = new URL(source.source_url);

                        if (
                            url.protocol === "https:" ||
                            url.protocol === "http:"
                        ) {
                            const link = createElement(
                                "a",
                                "source-link",
                                "Buka sumber informasi"
                            );

                            link.href = url.href;
                            link.target = "_blank";
                            link.rel = "noopener noreferrer";

                            sourceCard.appendChild(link);
                        }
                    } catch (error) {
                        console.warn("URL sumber tidak valid.");
                    }
                }

                sourceList.appendChild(sourceCard);
            });

            sourceSection.appendChild(sourceHeading);
            sourceSection.appendChild(sourceList);

            botCard.appendChild(sourceSection);
        }

        // =================================
        // LINK INFORMASI KAMPUS
        // =================================

        if (campusLinks.length > 0) {

            const linkSection = createElement(
                "div",
                "campus-link-section"
            );

            const linkHeading = createElement(
                "div",
                "campus-link-heading",
                "Tautan informasi terkait"
            );

            const linkList = createElement(
                "div",
                "campus-link-list"
            );

            campusLinks.forEach(item => {

                // Pastikan URL valid dan menggunakan HTTP/HTTPS.
                let validUrl;

                try {
                    validUrl = new URL(item.url);

                    if (
                        validUrl.protocol !== "https:" &&
                        validUrl.protocol !== "http:"
                    ) {
                        return;
                    }

                } catch (error) {
                    console.warn("URL kampus tidak valid.");
                    return;
                }

                const linkCard = createElement(
                    "div",
                    "campus-link-card"
                );

                const title = createElement(
                    "strong",
                    "campus-link-title",
                    item.title || "Informasi kampus"
                );

                linkCard.appendChild(title);

                if (item.description) {
                    const description = createElement(
                        "p",
                        "campus-link-description",
                        item.description
                    );

                    linkCard.appendChild(description);
                }

                const link = createElement(
                    "a",
                    "campus-link-button",
                    "Buka tautan informasi"
                );

                link.href = validUrl.href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";

                linkCard.appendChild(link);
                linkList.appendChild(linkCard);
            });

            if (linkList.children.length > 0) {
                linkSection.appendChild(linkHeading);
                linkSection.appendChild(linkList);

                botCard.appendChild(linkSection);
            }
        }

        // =================================
        // FEEDBACK JAWABAN
        // =================================

        if (messageId !== null) {

            const feedbackSection = createElement(
                "div",
                "feedback-section"
            );

            const feedbackTitle = createElement(
                "p",
                "",
                "Apakah jawaban ini membantu?"
            );

            const helpfulButton = createElement(
                "button",
                "feedback-button",
                "Ya, membantu"
            );

            helpfulButton.type = "button";

            const notHelpfulButton = createElement(
                "button",
                "feedback-button",
                "Belum membantu"
            );

            notHelpfulButton.type = "button";

            feedbackSection.appendChild(feedbackTitle);
            feedbackSection.appendChild(helpfulButton);
            feedbackSection.appendChild(notHelpfulButton);

            async function sendFeedback(rating, selectedButton) {

                helpfulButton.disabled = true;
                notHelpfulButton.disabled = true;

                try {

                    const response = await fetch(
                        "/api/chat/feedback",
                        {
                            method: "POST",

                            headers: {
                                "Content-Type": "application/json",
                                "X-CSRFToken": csrfToken
                            },

                            body: JSON.stringify({
                                message_id: messageId,
                                rating: rating,
                                comment: ""
                            })
                        }
                    );

                    const result = await response.json();

                    if (!response.ok || !result.success) {
                        throw new Error(
                            result.message || "Feedback gagal dikirim."
                        );
                    }

                    selectedButton.classList.add("selected");

                    feedbackTitle.textContent =
                        "Terima kasih atas feedback kamu!";

                } catch (error) {

                    helpfulButton.disabled = false;
                    notHelpfulButton.disabled = false;

                    feedbackTitle.textContent =
                        error.message;

                    console.error("Feedback error:", error);
                }
            }

            helpfulButton.addEventListener("click", () => {
                sendFeedback("helpful", helpfulButton);
            });

            notHelpfulButton.addEventListener("click", () => {
                sendFeedback("not_helpful", notHelpfulButton);
            });

            botCard.appendChild(feedbackSection);
        }

        messageArea.appendChild(botCard);

        scrollToBottom();
    }


    // =====================================
    // LOADING INDICATOR
    // =====================================

    function showTypingIndicator() {

        const typing = createElement(
            "div",
            "typing-indicator",
            "Asisten sedang menyiapkan jawaban..."
        );

        typing.id = "typing-indicator";

        messageArea.appendChild(typing);

        scrollToBottom();
    }


    function removeTypingIndicator() {

        const typing = document.getElementById(
            "typing-indicator"
        );

        if (typing) {
            typing.remove();
        }
    }


    // =====================================
    // SCROLL
    // =====================================

    function scrollToBottom() {

        messageArea.scrollTop =
            messageArea.scrollHeight;
    }


    // =====================================
    // KIRIM PESAN
    // =====================================

    async function sendMessage(message) {

        sendButton.disabled = true;
        messageInput.disabled = true;

        showTypingIndicator();

        try {

            const response = await fetch(
                "/api/chat/message",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken
                    },

                    body: JSON.stringify({
                        message: message
                    })
                }
            );

            const result = await response.json();

            removeTypingIndicator();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || "Pesan gagal dikirim."
                );
            }

            addBotMessage(
                result.answer,
                result.sources || [],
                result.bot_message_id,
                result.campus_links || []
            );

        } catch (error) {

            removeTypingIndicator();

            addBotMessage(
                "Maaf, terjadi gangguan saat memproses pertanyaanmu. Silakan coba kembali.",
                []
            );

            console.error("Chat error:", error);

        } finally {

            sendButton.disabled = false;
            messageInput.disabled = false;
            messageInput.focus();
        }
    }

    // =====================================
    // MENGHAPUS PERCAKAPAN
    // =====================================

    async function clearChat() {

        const confirmation = confirm(
            "Apakah kamu yakin ingin menghapus seluruh percakapan ini?"
        );

        if (!confirmation) {
            return;
        }

        clearChatButton.disabled = true;
        sendButton.disabled = true;
        messageInput.disabled = true;

        try {

            const response = await fetch(
                "/api/chat/clear",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken
                    }
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || "Percakapan gagal dihapus."
                );
            }

            // Kosongkan seluruh pesan pada halaman.
            messageArea.innerHTML = "";

            // Kembalikan tampilan awal chatbot.
            const emptyStateElement = createElement(
                "div",
                "empty-state"
            );

            emptyStateElement.id = "empty-state";

            const emptyIcon = createElement(
                "div",
                "empty-icon",
                "e"
            );

            const heading = createElement(
                "h2",
                "",
                "Halo! Selamat datang 👋"
            );

            const description = createElement(
                "p",
                "",
                "Saya asisten informasi eCampus. Silakan tanyakan informasi yang kamu butuhkan."
            );

            emptyStateElement.appendChild(emptyIcon);
            emptyStateElement.appendChild(heading);
            emptyStateElement.appendChild(description);

            messageArea.appendChild(emptyStateElement);

            // Reset judul percakapan.
            conversationTitle.textContent = "Percakapan baru";

            // Reset input.
            messageInput.value = "";
            messageInput.style.height = "auto";

            messageArea.scrollTop = 0;

            alert("Percakapan berhasil dihapus!");

        } catch (error) {

            console.error("Clear chat error:", error);

            alert(error.message);

        } finally {

            clearChatButton.disabled = false;
            sendButton.disabled = false;
            messageInput.disabled = false;
            messageInput.focus();
        }
    }

    clearChatButton.addEventListener(
    "click",
    clearChat
    );

    // =====================================
    // FORM SUBMIT
    // =====================================

    chatForm.addEventListener("submit", async (event) => {

        event.preventDefault();

        const message = messageInput.value.trim();

        if (!message || sendButton.disabled) {
            return;
        }

        if (emptyState) {
            emptyState.remove();
        }

        // Tampilkan pertanyaan pengguna.
        addUserMessage(message);

        // Kosongkan input.
        messageInput.value = "";
        messageInput.style.height = "auto";

        conversationTitle.textContent = "Percakapan";

        // Kirim ke backend.
        await sendMessage(message);
    });


    // =====================================
    // TEXTAREA AUTO RESIZE
    // =====================================

    messageInput.addEventListener("input", () => {

        messageInput.style.height = "auto";

        messageInput.style.height =
            Math.min(messageInput.scrollHeight, 120) + "px";
    });


    // =====================================
    // ENTER UNTUK KIRIM
    // SHIFT + ENTER UNTUK BARIS BARU
    // =====================================

    messageInput.addEventListener("keydown", (event) => {

        if (
            event.key === "Enter" &&
            !event.shiftKey
        ) {
            event.preventDefault();

            chatForm.requestSubmit();
        }
    });


    // =====================================
    // MEMUAT RIWAYAT PERCAKAPAN
    // =====================================

    async function loadChatHistory() {

        try {

            const response = await fetch(
                "/api/chat/history"
            );

            const result = await response.json();

            if (!response.ok || !result.success) {
                return;
            }

            if (!result.messages || result.messages.length === 0) {
                return;
            }

            if (emptyState) {
                emptyState.remove();
            }

            conversationTitle.textContent = "Percakapan";

            result.messages.forEach(message => {

                if (message.sender === "user") {

                    addUserMessage(message.message);

                } else if (message.sender === "bot") {

                    // Riwayat saat ini menyimpan teks pesan.
                    // Referensi sumber akan ditambahkan
                    // kembali pada pengembangan berikutnya.
                    addBotMessage(
                        message.message,
                        [],
                        message.id
                    );
                }
            });

        } catch (error) {

            console.error(
                "Gagal memuat riwayat percakapan:",
                error
            );
        }
    }


    // Muat percakapan saat halaman dibuka.
    loadChatHistory();

});
