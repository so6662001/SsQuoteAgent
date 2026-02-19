<template>
  <div class="app">
    <header class="header">
      <div class="header-inner">
        <div class="logo">🏗️</div>
        <h1>钢材智能报价</h1>
      </div>
    </header>

    <main class="chat-container" ref="chatContainer">
      <div class="messages">
        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          :class="['message', msg.role === 'user' ? 'message-user' : 'message-bot']"
        >
          <div class="message-avatar">
            {{ msg.role === 'user' ? '👤' : '🤖' }}
          </div>
          <div class="message-content">
            <div class="message-bubble" v-html="formatMessage(msg.content)"></div>
            <div v-if="msg.quoteResults && msg.quoteResults.length > 0" class="quote-cards">
              <div
                v-for="qr in msg.quoteResults"
                :key="qr.inquiry_item?.category"
                class="quote-group"
              >
                <div
                  v-for="opt in qr.options"
                  :key="opt.option_label"
                  class="quote-card"
                  :class="{ 'card-recommended': !opt.is_exact_match }"
                  @click="selectOption(opt.option_label)"
                >
                  <div class="card-header">
                    <span class="card-label">方案{{ opt.option_label }}</span>
                    <span class="card-tag" :class="opt.is_exact_match ? 'tag-exact' : 'tag-alt'">
                      {{ opt.is_exact_match ? '精确匹配' : '替代推荐' }}
                    </span>
                  </div>
                  <div class="card-body">
                    <div class="card-title">{{ opt.category_name }} {{ opt.spec }}</div>
                    <div class="card-info" v-if="opt.material">材质: {{ opt.material }}</div>
                    <div class="card-info" v-if="opt.origin">产地: {{ opt.origin }}</div>
                    <div class="card-price">¥{{ opt.unit_price }}<span class="price-unit">/吨</span></div>
                    <div class="card-total">
                      {{ opt.quantity }}吨 = ¥{{ opt.total_amount.toLocaleString() }}
                    </div>
                    <div class="card-stock">库存: {{ opt.stock_quantity }}吨</div>
                  </div>
                </div>
              </div>
            </div>
            <div v-if="msg.orderUrl" class="order-link">
              <a :href="msg.orderUrl" target="_blank">📦 查看订单</a>
            </div>
            <div class="message-time">{{ msg.time }}</div>
          </div>
        </div>

        <div v-if="loading" class="message message-bot">
          <div class="message-avatar">🤖</div>
          <div class="message-content">
            <div class="message-bubble typing">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>
      </div>
    </main>

    <footer class="input-bar">
      <div class="input-inner">
        <button
          class="btn-voice"
          :class="{ recording: isRecording }"
          @mousedown="startRecording"
          @mouseup="stopRecording"
          @touchstart.prevent="startRecording"
          @touchend.prevent="stopRecording"
          :title="isRecording ? '松开发送' : '按住说话'"
        >
          <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor">
            <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm-1-9c0-.55.45-1 1-1s1 .45 1 1v6c0 .55-.45 1-1 1s-1-.45-1-1V5z"/>
            <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/>
          </svg>
          <span v-if="isRecording" class="recording-pulse"></span>
        </button>

        <input
          v-model="inputText"
          class="text-input"
          placeholder="输入询价信息，如：螺纹钢Φ20 HRB400E 100吨"
          @keydown.enter="sendText"
        />

        <button class="btn-send" @click="sendText" :disabled="!inputText.trim()">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor">
            <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
          </svg>
        </button>
      </div>
    </footer>
  </div>
</template>

<script>
const API_BASE = '/api/chat';

export default {
  name: 'App',
  data() {
    return {
      sessionId: '',
      messages: [],
      inputText: '',
      loading: false,
      isRecording: false,
      mediaRecorder: null,
      audioChunks: [],
    };
  },
  async mounted() {
    await this.createSession();
    this.addBotMessage('您好！我是钢材报价助手。\n\n请告诉我您需要的钢材品种、规格、材质和数量，我来为您查询最优报价。\n\n💡 您可以直接输入文字，也可以按住麦克风按钮语音询价。');
  },
  methods: {
    async createSession() {
      try {
        const resp = await fetch(`${API_BASE}/session/create`, { method: 'POST' });
        const data = await resp.json();
        this.sessionId = data.session_id;
      } catch (e) {
        console.error('创建会话失败:', e);
      }
    },

    formatMessage(text) {
      if (!text) return '';
      return text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n/g, '<br/>');
    },

    addBotMessage(content, extra = {}) {
      this.messages.push({
        role: 'bot',
        content,
        time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
        ...extra,
      });
      this.$nextTick(() => this.scrollToBottom());
    },

    addUserMessage(content) {
      this.messages.push({
        role: 'user',
        content,
        time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
      });
      this.$nextTick(() => this.scrollToBottom());
    },

    scrollToBottom() {
      const container = this.$refs.chatContainer;
      if (container) {
        container.scrollTop = container.scrollHeight;
      }
    },

    async sendText() {
      const text = this.inputText.trim();
      if (!text) return;

      this.addUserMessage(text);
      this.inputText = '';
      this.loading = true;

      try {
        const resp = await fetch(`${API_BASE}/send`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            session_id: this.sessionId,
            channel: 'h5',
            message_type: 'text',
            content: text,
          }),
        });
        const reply = await resp.json();
        this.sessionId = reply.session_id || this.sessionId;
        this.addBotMessage(reply.message, {
          quoteResults: reply.quote_results,
          orderUrl: reply.order_url,
        });
      } catch (e) {
        this.addBotMessage('网络异常，请稍后重试。');
      } finally {
        this.loading = false;
      }
    },

    async startRecording() {
      if (this.isRecording) return;
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        this.mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
        this.audioChunks = [];

        this.mediaRecorder.ondataavailable = (e) => {
          if (e.data.size > 0) this.audioChunks.push(e.data);
        };

        this.mediaRecorder.onstop = async () => {
          const blob = new Blob(this.audioChunks, { type: 'audio/webm' });
          stream.getTracks().forEach(t => t.stop());
          await this.sendVoice(blob);
        };

        this.mediaRecorder.start();
        this.isRecording = true;
      } catch (e) {
        console.error('录音失败:', e);
        this.addBotMessage('无法访问麦克风，请检查浏览器权限设置。');
      }
    },

    stopRecording() {
      if (!this.isRecording || !this.mediaRecorder) return;
      this.mediaRecorder.stop();
      this.isRecording = false;
    },

    async sendVoice(blob) {
      this.addUserMessage('🎤 [语音消息]');
      this.loading = true;

      try {
        const reader = new FileReader();
        const base64 = await new Promise((resolve) => {
          reader.onloadend = () => resolve(reader.result.split(',')[1]);
          reader.readAsDataURL(blob);
        });

        const resp = await fetch(`${API_BASE}/send`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            session_id: this.sessionId,
            channel: 'h5',
            message_type: 'voice',
            voice_data: base64,
            voice_format: 'webm',
          }),
        });
        const reply = await resp.json();
        this.sessionId = reply.session_id || this.sessionId;
        this.addBotMessage(reply.message, {
          quoteResults: reply.quote_results,
          orderUrl: reply.order_url,
        });
      } catch (e) {
        this.addBotMessage('语音发送失败，请重试或使用文字输入。');
      } finally {
        this.loading = false;
      }
    },

    selectOption(label) {
      this.inputText = label;
      this.sendText();
    },
  },
};
</script>

<style>
:root {
  --primary: #1a56db;
  --primary-light: #e8f0fe;
  --bg: #f5f7fa;
  --white: #ffffff;
  --text: #1f2937;
  --text-secondary: #6b7280;
  --border: #e5e7eb;
  --shadow: 0 1px 3px rgba(0,0,0,0.08);
  --radius: 12px;
}

.app {
  display: flex;
  flex-direction: column;
  height: 100vh;
  height: 100dvh;
  background: var(--bg);
  max-width: 480px;
  margin: 0 auto;
}

.header {
  background: linear-gradient(135deg, var(--primary), #2563eb);
  color: white;
  padding: 0 16px;
  flex-shrink: 0;
  z-index: 10;
  box-shadow: 0 2px 8px rgba(26,86,219,0.3);
}
.header-inner {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 56px;
}
.logo { font-size: 24px; }
.header h1 { font-size: 18px; font-weight: 600; }

.chat-container {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  scroll-behavior: smooth;
  -webkit-overflow-scrolling: touch;
}

.messages {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.message {
  display: flex;
  gap: 8px;
  max-width: 92%;
  animation: fadeIn 0.3s ease;
}
.message-user {
  flex-direction: row-reverse;
  align-self: flex-end;
}
.message-bot {
  align-self: flex-start;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
  background: var(--white);
  box-shadow: var(--shadow);
}

.message-content { flex: 1; min-width: 0; }

.message-bubble {
  padding: 10px 14px;
  border-radius: var(--radius);
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}
.message-user .message-bubble {
  background: var(--primary);
  color: white;
  border-bottom-right-radius: 4px;
}
.message-bot .message-bubble {
  background: var(--white);
  color: var(--text);
  border-bottom-left-radius: 4px;
  box-shadow: var(--shadow);
}

.message-time {
  font-size: 11px;
  color: var(--text-secondary);
  margin-top: 4px;
  padding: 0 4px;
}
.message-user .message-time { text-align: right; }

/* Typing indicator */
.typing {
  display: flex;
  gap: 4px;
  padding: 12px 18px;
}
.typing span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--text-secondary);
  animation: bounce 1.4s infinite;
}
.typing span:nth-child(2) { animation-delay: 0.2s; }
.typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes bounce {
  0%, 60%, 100% { transform: translateY(0); }
  30% { transform: translateY(-6px); }
}

/* Quote cards */
.quote-cards {
  margin-top: 8px;
}
.quote-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.quote-card {
  background: var(--white);
  border: 1.5px solid var(--border);
  border-radius: var(--radius);
  padding: 12px;
  cursor: pointer;
  transition: all 0.2s;
}
.quote-card:hover, .quote-card:active {
  border-color: var(--primary);
  box-shadow: 0 2px 8px rgba(26,86,219,0.15);
}
.card-recommended {
  border-color: #fbbf24;
  background: #fffbeb;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.card-label {
  font-weight: 700;
  font-size: 15px;
  color: var(--primary);
}
.card-tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  font-weight: 500;
}
.tag-exact { background: #d1fae5; color: #065f46; }
.tag-alt { background: #fef3c7; color: #92400e; }
.card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 4px;
}
.card-info {
  font-size: 13px;
  color: var(--text-secondary);
}
.card-price {
  font-size: 22px;
  font-weight: 700;
  color: #dc2626;
  margin: 6px 0 2px;
}
.price-unit {
  font-size: 13px;
  font-weight: 400;
  color: var(--text-secondary);
}
.card-total {
  font-size: 13px;
  color: var(--text);
}
.card-stock {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 4px;
}

.order-link {
  margin-top: 8px;
}
.order-link a {
  display: inline-block;
  padding: 8px 16px;
  background: #059669;
  color: white;
  border-radius: 8px;
  text-decoration: none;
  font-size: 14px;
  font-weight: 500;
}

/* Input bar */
.input-bar {
  flex-shrink: 0;
  background: var(--white);
  border-top: 1px solid var(--border);
  padding: 10px 12px;
  padding-bottom: max(10px, env(safe-area-inset-bottom));
}
.input-inner {
  display: flex;
  gap: 8px;
  align-items: center;
}

.btn-voice {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: none;
  background: var(--primary-light);
  color: var(--primary);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  position: relative;
  transition: all 0.2s;
}
.btn-voice:active, .btn-voice.recording {
  background: var(--primary);
  color: white;
  transform: scale(1.1);
}
.recording-pulse {
  position: absolute;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  border: 2px solid var(--primary);
  animation: pulse 1s infinite;
}
@keyframes pulse {
  0% { transform: scale(1); opacity: 1; }
  100% { transform: scale(1.6); opacity: 0; }
}

.text-input {
  flex: 1;
  height: 44px;
  border: 1.5px solid var(--border);
  border-radius: 22px;
  padding: 0 16px;
  font-size: 14px;
  outline: none;
  transition: border-color 0.2s;
  color: var(--text);
}
.text-input:focus {
  border-color: var(--primary);
}
.text-input::placeholder {
  color: #9ca3af;
}

.btn-send {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: none;
  background: var(--primary);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: all 0.2s;
}
.btn-send:disabled {
  background: var(--border);
  cursor: not-allowed;
}
.btn-send:not(:disabled):hover {
  background: #1e40af;
}
</style>
