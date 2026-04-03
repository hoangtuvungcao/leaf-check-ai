class ChatbotWidget {
    constructor() {
        this.storageKey = 'leaf_check_chatbot_session_v1';
        this.maxStoredMessages = 60;
        this.maxStoredHistory = 120;
        this.isOpen = false;
        this.messages = [];
        this.chatHistory = [];
        this.serverSessionId = null;
        this.isTyping = false;
        this.init();
    }
    init() {
        this.createWidget();
        this.attachEvents();
        const restored = this.restoreSession();
        if (!restored) {
            setTimeout(() => {
                if (!this.isOpen) this.toggleChat(true);
            }, 1500);
        }
        if (window.matchMedia("(max-width: 768px)").matches && window.visualViewport) {
            this.adjustMobileHeight();
            window.visualViewport.addEventListener('resize', () => this.adjustMobileHeight());
        }
    }
    getWelcomeMarkup() {
        return `
            <div class="chatbot-welcome">
                <div class="welcome-icon">👋</div>
                <h4>Xin chào! Tôi là chuyên gia AI</h4>
                <p>Tôi có thể giúp bạn:</p>
                <ul>
                    <li>- Chẩn đoán bệnh trên lá</li>
                    <li>- Tư vấn phác đồ điều trị</li>
                    <li>- Hướng dẫn chăm sóc cây</li>
                </ul>
                <p><strong>Bấm vào 📷 để gửi ảnh chẩn đoán!</strong></p>
            </div>
        `;
    }
    adjustMobileHeight() {
        const chatWindow = document.getElementById('chatbot-window');
        if (!chatWindow || chatWindow.classList.contains('hidden') || !window.visualViewport) return;
        const viewportHeight = window.visualViewport.height;
        const navbar = document.getElementById('mainNavbar');
        const navbarHeight = navbar ? navbar.offsetHeight : 0;
        const safeHeight = Math.min(viewportHeight - navbarHeight - 40, 550);
        chatWindow.style.height = `${safeHeight}px`;
        chatWindow.style.maxHeight = `${safeHeight}px`;
    }
    createWidget() {
        const chatHTML = `
            <button id="chatbot-toggle" class="chatbot-toggle" title="Hỏi chuyên gia">💬</button>
            <div id="chatbot-window" class="chatbot-window hidden">
                <div class="chatbot-header">
                    <div class="chatbot-title">
                        <span class="chatbot-icon">🌿</span>
                        <div>
                            <h3>Chuyên Gia Cây Trồng</h3>
                            <p class="chatbot-status">Online - Sẵn sàng tư vấn</p>
                        </div>
                    </div>
                    <div class="chatbot-actions">
                        <button class="chatbot-refresh" id="chatbot-refresh" title="Đoạn chat mới">🔄</button>
                        <button class="chatbot-close" id="chatbot-close">✕</button>
                    </div>
                </div>
                <div class="chatbot-messages" id="chatbot-messages">
                    ${this.getWelcomeMarkup()}
                </div>
                <div class="chatbot-input-area">
                    <button class="chatbot-upload-btn" id="chatbot-upload-btn" title="Gửi ảnh">📷</button>
                    <input type="file" id="chatbot-file-input" accept="image/*" style="display: none;">
                    <input type="text" id="chatbot-input" class="chatbot-input" placeholder="Hỏi AI về bệnh cây...">
                    <button class="chatbot-send-btn" id="chatbot-send">➤</button>
                </div>
            </div>
        `;
        const container = document.createElement('div');
        container.id = 'chatbot-container';
        container.innerHTML = chatHTML;
        document.body.appendChild(container);
    }
    attachEvents() {
        const toggleBtn = document.getElementById('chatbot-toggle');
        const closeBtn = document.getElementById('chatbot-close');
        const refreshBtn = document.getElementById('chatbot-refresh');
        const sendBtn = document.getElementById('chatbot-send');
        const input = document.getElementById('chatbot-input');
        const uploadBtn = document.getElementById('chatbot-upload-btn');
        const fileInput = document.getElementById('chatbot-file-input');
        toggleBtn.addEventListener('click', () => this.toggleChat());
        closeBtn.addEventListener('click', () => this.toggleChat(false));
        refreshBtn.addEventListener('click', () => this.refreshChat());
        sendBtn.addEventListener('click', () => this.sendMessage());
        input.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.sendMessage();
        });
        uploadBtn.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) this.autoAnalyze(e.target.files[0]);
        });
    }
    toggleChat(force) {
        this.isOpen = force !== undefined ? force : !this.isOpen;
        const windowElem = document.getElementById('chatbot-window');
        const toggleBtn = document.getElementById('chatbot-toggle');
        if (this.isOpen) {
            windowElem.classList.remove('hidden');
            toggleBtn.innerHTML = '✕';
            this.scrollToBottom();
            toggleBtn.style.visibility = 'hidden';
            toggleBtn.style.opacity = '0';
            if (window.matchMedia("(max-width: 768px)").matches) {
                this.adjustMobileHeight();
            }
        } else {
            windowElem.classList.add('hidden');
            toggleBtn.innerHTML = '💬';
            toggleBtn.style.visibility = 'visible';
            toggleBtn.style.opacity = '1';
        }
        this.persistSession();
    }
    refreshChat() {
        this.messages = [];
        this.chatHistory = [];
        const messagesContainer = document.getElementById('chatbot-messages');
        messagesContainer.innerHTML = `
            <div class="chatbot-welcome">
                <div class="welcome-icon">🔄</div>
                <h4>Đã làm mới cuộc hội thoại</h4>
                <p>Tôi đã sẵn sàng nhận câu hỏi mới!</p>
            </div>
        `;
        this.persistSession();
    }
    async sendMessage() {
        const input = document.getElementById('chatbot-input');
        const message = input.value.trim();
        if (!message || this.isTyping) return;
        input.value = '';
        this.addMessage(message, 'user');
        this.showTyping();
        try {
            const response = await fetch('/api/chat/message', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    tin_nhan: message,
                    session_id: this.serverSessionId,
                    lich_su: this.chatHistory
                })
            });
            const data = await response.json();
            this.hideTyping();
            if (data.success) {
                this.serverSessionId = data.session_id || this.serverSessionId;
                this.addMessage(data.message, 'bot');
                this.chatHistory.push({ role: 'user', parts: [{ text: message }] });
                this.chatHistory.push({ role: 'model', parts: [{ text: data.message }] });
                this.trimStoredState();
                this.persistSession();
            } else {
                let errorMsg = data.error || data.detail || data.message || "AI hiện đang quá tải.";
                if (errorMsg.includes("503") || errorMsg.includes("overloaded")) {
                    errorMsg = "🚀 AI hiện đang bận do có quá nhiều người cùng hỏi. Bạn vui lòng chờ khoảng 10 giây rồi bấm gửi lại giúp tôi nhé!";
                }
                this.addMessage("⚠️ " + errorMsg, 'bot');
            }
        } catch (error) {
            this.hideTyping();
            this.addMessage("❌ Lỗi kết nối máy chủ.", 'bot');
        }
    }
    async autoAnalyze(file) {
        if (!file || this.isTyping) return;
        const imageUrl = URL.createObjectURL(file);
        this.addMessage("", 'user', imageUrl, file.name || 'Ảnh đã gửi');
        this.showTyping();
        const formData = new FormData();
        formData.append('file', file);
        if (this.serverSessionId) {
            formData.append('session_id', this.serverSessionId);
        }
        try {
            const response = await fetch('/api/chat/analyze-with-yolo', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            this.hideTyping();
            if (data.success) {
                this.serverSessionId = data.session_id || this.serverSessionId;
                this.addMessage(data.message, 'bot');
                this.chatHistory.push({ role: 'user', parts: [{ text: "Hãy phân tích bệnh và đưa ra phác đồ điều trị cho ảnh này." }] });
                this.chatHistory.push({ role: 'model', parts: [{ text: data.message }] });
                this.trimStoredState();
                this.persistSession();
            } else {
                let errorMsg = data.error || data.detail || "Không thể phân tích ảnh lúc này.";
                if (errorMsg.includes("503") || errorMsg.includes("overloaded")) {
                    errorMsg = "🚀 AI đang quá tải xử lý hình ảnh. Bạn hãy thử lại sau ít giây nhé!";
                }
                this.addMessage("⚠️ " + errorMsg, 'bot');
            }
        } catch (error) {
            this.hideTyping();
            this.addMessage("❌ Lỗi xử lý ảnh.", 'bot');
        }
    }
    addMessage(text, side, imageUrl = null, imageLabel = null, persist = true) {
        const message = {
            text,
            side,
            imageUrl,
            hasImage: Boolean(imageUrl || imageLabel),
            imageLabel: imageLabel || null,
            time: this.getCurrentTime()
        };
        this.messages.push({
            text: message.text,
            side: message.side,
            hasImage: message.hasImage,
            imageLabel: message.imageLabel,
            time: message.time
        });
        this.trimStoredState();
        this.renderMessage(message);
        if (persist) {
            this.persistSession();
        }
    }
    renderMessage(message) {
        const messagesContainer = document.getElementById('chatbot-messages');
        const msgDiv = document.createElement('div');
        msgDiv.className = `chatbot-message chatbot-message-${message.side}`;
        let content = '';
        if (message.imageUrl) {
            content += `<img src="${message.imageUrl}" class="message-image" onload="window.chatbot.scrollToBottom()">`;
        } else if (message.hasImage) {
            content += `
                <div class="message-image message-image-placeholder">
                    <span>📷 ${this.escapeHtml(message.imageLabel || 'Ảnh đã gửi')}</span>
                </div>
            `;
        }
        if (message.text) {
            content += `<div class="message-content">${this.formatMessage(message.text)}</div>`;
        }
        msgDiv.innerHTML = `
            ${content}
            <div class="message-time">${message.time}</div>
        `;
        messagesContainer.appendChild(msgDiv);
        this.scrollToBottom();
    }
    renderMessages() {
        const messagesContainer = document.getElementById('chatbot-messages');
        messagesContainer.innerHTML = '';
        if (this.messages.length === 0) {
            messagesContainer.innerHTML = this.getWelcomeMarkup();
            return;
        }
        this.messages.forEach((message) => {
            this.renderMessage(message);
        });
    }
    persistSession() {
        try {
            const state = {
                isOpen: this.isOpen,
                messages: this.messages.slice(-this.maxStoredMessages),
                chatHistory: this.chatHistory.slice(-this.maxStoredHistory),
                serverSessionId: this.serverSessionId
            };
            window.localStorage.setItem(this.storageKey, JSON.stringify(state));
        } catch (error) {
            console.warn('Unable to persist chatbot session', error);
        }
    }
    restoreSession() {
        try {
            const raw = window.localStorage.getItem(this.storageKey);
            if (!raw) {
                return false;
            }
            const state = JSON.parse(raw);
            this.messages = Array.isArray(state.messages) ? state.messages : [];
            this.chatHistory = Array.isArray(state.chatHistory) ? state.chatHistory : [];
            this.serverSessionId = state.serverSessionId || null;
            this.renderMessages();
            if (state.isOpen) {
                this.toggleChat(true);
            } else {
                this.persistSession();
            }
            return this.messages.length > 0 || Boolean(state.isOpen);
        } catch (error) {
            console.warn('Unable to restore chatbot session', error);
            return false;
        }
    }
    trimStoredState() {
        if (this.messages.length > this.maxStoredMessages) {
            this.messages = this.messages.slice(-this.maxStoredMessages);
        }
        if (this.chatHistory.length > this.maxStoredHistory) {
            this.chatHistory = this.chatHistory.slice(-this.maxStoredHistory);
        }
    }
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    showTyping() {
        if (this.isTyping) return;
        this.isTyping = true;
        const messagesContainer = document.getElementById('chatbot-messages');
        const typingDiv = document.createElement('div');
        typingDiv.className = 'chatbot-message chatbot-message-bot typing';
        typingDiv.id = 'chatbot-typing';
        typingDiv.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';
        messagesContainer.appendChild(typingDiv);
        this.scrollToBottom();
    }
    hideTyping() {
        this.isTyping = false;
        const typingDiv = document.getElementById('chatbot-typing');
        if (typingDiv) typingDiv.remove();
    }
    formatMessage(text) {
        return text
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.+?)\*/g, '<em>$1</em>')
            .replace(/\n/g, '<br>')
            .replace(/^- (.+)$/gm, '<li>$1</li>');
    }
    getCurrentTime() {
        const now = new Date();
        return `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`;
    }
    scrollToBottom() {
        const messagesContainer = document.getElementById('chatbot-messages');
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
}
document.addEventListener('DOMContentLoaded', () => {
    window.chatbot = new ChatbotWidget();
});
