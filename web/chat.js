// 法律问答助手 - 前端交互逻辑

(function() {
    'use strict';

    // ============== 配置 ==============
    const API_BASE = window.location.origin;
    const CHAT_API = `${API_BASE}/api/chat`;

    // ============== 状态 ==============
    let userType = 'public';
    let conversationId = null;
    let isLoading = false;

    // ============== DOM 元素 ==============
    const chatMessages = document.getElementById('chat-messages');
    const questionInput = document.getElementById('question-input');
    const sendBtn = document.getElementById('send-btn');
    const btnPublic = document.getElementById('btn-public');
    const btnLawyer = document.getElementById('btn-lawyer');
    const sourcesPanel = document.getElementById('sources-panel');
    const sourcesContent = document.getElementById('sources-content');
    const closePanel = document.getElementById('close-panel');
    const loadingOverlay = document.getElementById('loading-overlay');

    // ============== 工具函数 ==============

    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function showLoading() {
        isLoading = true;
        loadingOverlay.classList.remove('hidden');
        sendBtn.disabled = true;
        questionInput.disabled = true;
    }

    function hideLoading() {
        isLoading = false;
        loadingOverlay.classList.add('hidden');
        sendBtn.disabled = false;
        questionInput.disabled = false;
        questionInput.focus();
    }

    function autoResizeTextarea() {
        questionInput.style.height = 'auto';
        questionInput.style.height = Math.min(questionInput.scrollHeight, 150) + 'px';
    }

    // ============== UI 渲染 ==============

    function addMessage(role, content, sources = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message message-${role}`;

        const avatar = role === 'user' ? '👤' : '🤖';
        
        messageDiv.innerHTML = `
            <div class="message-avatar">${avatar}</div>
            <div class="message-content">
                <div class="message-text">${formatContent(content)}</div>
            </div>
        `;

        chatMessages.appendChild(messageDiv);
        scrollToBottom();

        // 如果有来源，保存到面板
        if (sources && sources.length > 0) {
            window.lastSources = sources;
        }
    }

    function formatContent(text) {
        // 简单的文本格式化
        let html = escapeHtml(text);
        
        // 换行符处理
        html = html.replace(/\n\n/g, '</p><p>');
        html = html.replace(/\n/g, '<br>');
        html = '<p>' + html + '</p>';
        
        // 法条引用高亮
        html = html.replace(/第([一二三四五六七八九十百千零\d]+)条/g, '<span class="law-ref">第$1条</span>');
        
        // 加粗处理
        html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
        
        return html;
    }

    function updateSourcesPanel(sources) {
        if (!sources || sources.length === 0) {
            sourcesContent.innerHTML = '<p class="empty-hint">暂无参考资料</p>';
            return;
        }

        let html = '';

        // 法律来源
        const lawSources = sources.filter(s => s.type === 'law');
        if (lawSources.length > 0) {
            html += '<div class="source-section">';
            html += '<h4>📜 相关法条</h4>';
            lawSources.forEach(law => {
                html += `
                    <div class="source-item law-source">
                        <div class="source-title">${escapeHtml(law.title)} ${escapeHtml(law.article || '')}</div>
                        <div class="source-content">${escapeHtml(law.content || '')}</div>
                    </div>
                `;
            });
            html += '</div>';
        }

        // 案例来源
        const caseSources = sources.filter(s => s.type === 'case');
        if (caseSources.length > 0) {
            html += '<div class="source-section">';
            html += '<h4>📋 相关案例</h4>';
            caseSources.forEach(caseItem => {
                html += `
                    <div class="source-item case-source">
                        <div class="source-title">${escapeHtml(caseItem.accusation || '未知罪名')}</div>
                        <div class="source-content">${escapeHtml((caseItem.fact || '').substring(0, 200))}...</div>
                        <div class="source-result">${escapeHtml(caseItem.result || '')}</div>
                    </div>
                `;
            });
            html += '</div>';
        }

        sourcesContent.innerHTML = html;
        sourcesPanel.classList.add('open');
    }

    // ============== API 调用 ==============

    async function sendQuestion() {
        const question = questionInput.value.trim();
        if (!question || isLoading) return;

        // 清空输入
        questionInput.value = '';
        autoResizeTextarea();

        // 添加用户消息
        addMessage('user', question);

        // 显示加载
        showLoading();

        try {
            const response = await fetch(CHAT_API, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    question: question,
                    user_type: userType,
                    conversation_id: conversationId,
                }),
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();

            // 更新会话 ID
            conversationId = data.conversation_id;

            // 显示回答
            addMessage('bot', data.answer, data.sources);

            // 更新来源面板
            if (data.sources && data.sources.length > 0) {
                updateSourcesPanel(data.sources);
            }

        } catch (error) {
            console.error('API Error:', error);
            addMessage('bot', '抱歉，发生了错误。请稍后重试。\n\n错误信息：' + error.message);
        } finally {
            hideLoading();
        }
    }

    // ============== 事件绑定 ==============

    // 发送按钮
    sendBtn.addEventListener('click', sendQuestion);

    // 输入框事件
    questionInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendQuestion();
        }
    });

    questionInput.addEventListener('input', autoResizeTextarea);

    // 用户类型切换
    btnPublic.addEventListener('click', () => {
        userType = 'public';
        btnPublic.classList.add('active');
        btnLawyer.classList.remove('active');
    });

    btnLawyer.addEventListener('click', () => {
        userType = 'lawyer';
        btnLawyer.classList.add('active');
        btnPublic.classList.remove('active');
    });

    // 关闭来源面板
    closePanel.addEventListener('click', () => {
        sourcesPanel.classList.remove('open');
    });

    // 初始化
    questionInput.focus();

})();
