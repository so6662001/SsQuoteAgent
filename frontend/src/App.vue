<template>
  <div class="app">
    <header class="app-header">
      <div class="header-content">
        <div class="logo">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M2 20h20M4 20V8l8-4 8 4v12M8 20v-6h8v6M8 10h.01M16 10h.01"/>
          </svg>
          <span>钢铁报价助手</span>
        </div>
        <div class="session-info" v-if="sessionId">
          <span class="status-dot" :class="statusClass"></span>
          <span class="status-text">{{ statusLabel }}</span>
        </div>
      </div>
    </header>

    <main class="chat-container" ref="chatContainer">
      <div class="welcome" v-if="messages.length === 0">
        <div class="welcome-icon">
          <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#4f6ef7" stroke-width="1.5">
            <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>
          </svg>
        </div>
        <h2>欢迎使用钢铁报价助手</h2>
        <p>发送文字或语音告诉我您需要的钢铁商品，我来为您快速报价</p>
        <div class="quick-actions">
          <button v-for="q in quickQueries" :key="q" @click="sendQuickQuery(q)" class="quick-btn">
            {{ q }}
          </button>
        </div>
      </div>

      <div class="messages" v-else>
        <div v-for="(msg, idx) in messages" :key="idx"
             class="message" :class="msg.role === 'user' ? 'msg-user' : 'msg-bot'">
          <div class="msg-avatar" v-if="msg.role === 'bot'">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2">
              <circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01"/>
            </svg>
          </div>
          <div class="msg-content">
            <div class="msg-bubble" v-html="formatMessage(msg.content)"></div>
            <div class="msg-time">{{ formatTime(msg.time) }}</div>
          </div>
          <div class="msg-avatar user-avatar" v-if="msg.role === 'user'">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2">
              <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/><circle cx="12" cy="7" r="4"/>
            </svg>
          </div>
        </div>

        <div v-if="isLoading" class="message msg-bot">
          <div class="msg-avatar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2">
              <circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01"/>
            </svg>
          </div>
          <div class="msg-content">
            <div class="msg-bubble typing">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>
      </div>

      <div class="suggestions" v-if="suggestions.length > 0">
        <button v-for="s in suggestions" :key="s" @click="sendQuickQuery(s)" class="suggest-btn">
          {{ s }}
        </button>
      </div>
    </main>

    <footer class="input-bar">
      <div class="input-wrapper">
        <button class="voice-btn" :class="{ recording: isRecording }"
                @mousedown="startRecording" @mouseup="stopRecording"
                @touchstart.prevent="startRecording" @touchend.prevent="stopRecording">
          <svg v-if="!isRecording" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 1a3 3 0 00-3 3v8a3 3 0 006 0V4a3 3 0 00-3-3z"/>
            <path d="M19 10v2a7 7 0 01-14 0v-2M12 19v4M8 23h8"/>
          </svg>
          <div v-else class="recording-wave">
            <span></span><span></span><span></span><span></span>
          </div>
        </button>
        <input v-model="inputText" @keydown.enter="sendText"
               placeholder="输入询价信息，如：螺纹钢Φ20 HRB400E 50吨"
               :disabled="isLoading" class="text-input" />
        <button class="send-btn" @click="sendText" :disabled="!inputText.trim() || isLoading">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>
          </svg>
        </button>
      </div>
      <div class="recording-hint" v-if="isRecording">
        松开发送语音
      </div>
    </footer>
  </div>
</template>

<script>
import { sendMessage } from './utils/api.js'
import { AudioRecorder } from './utils/recorder.js'

export default {
  name: 'App',
  data() {
    return {
      messages: [],
      inputText: '',
      sessionId: null,
      currentStatus: '',
      isLoading: false,
      isRecording: false,
      suggestions: [],
      recorder: new AudioRecorder(),
      quickQueries: [
        '螺纹钢Φ20 HRB400E 沙钢 50吨',
        '热轧卷板3.0*1500 30吨',
        'H型钢200*200 20吨',
        '角钢50*5 10吨',
      ],
    }
  },
  computed: {
    statusClass() {
      const map = {
        collecting: 'status-yellow',
        confirming: 'status-blue',
        quoting: 'status-green',
        negotiating: 'status-orange',
        completed: 'status-green',
      }
      return map[this.currentStatus] || 'status-gray'
    },
    statusLabel() {
      const map = {
        collecting: '收集信息中',
        confirming: '确认信息',
        quoting: '报价中',
        negotiating: '价格协商',
        ordering: '下单中',
        completed: '已完成',
        cancelled: '已取消',
      }
      return map[this.currentStatus] || '等待中'
    },
  },
  methods: {
    async sendText() {
      const text = this.inputText.trim()
      if (!text || this.isLoading) return

      this.inputText = ''
      this.suggestions = []
      await this._send({ message_type: 'text', content: text })
    },

    async sendQuickQuery(text) {
      this.suggestions = []
      await this._send({ message_type: 'text', content: text })
    },

    async startRecording() {
      const ok = await this.recorder.start()
      if (ok) this.isRecording = true
    },

    async stopRecording() {
      if (!this.isRecording) return
      this.isRecording = false
      const base64 = await this.recorder.stop()
      if (base64) {
        await this._send({ message_type: 'voice', voice_data: base64, content: null })
      }
    },

    async _send(extra) {
      const userMsg = {
        role: 'user',
        content: extra.message_type === 'voice' ? '[语音消息]' : extra.content,
        time: new Date().toISOString(),
      }
      this.messages.push(userMsg)
      this.isLoading = true
      this.scrollToBottom()

      try {
        const payload = {
          session_id: this.sessionId,
          channel: 'h5',
          ...extra,
        }

        const res = await sendMessage(payload)
        this.sessionId = res.session_id
        this.currentStatus = res.status

        this.messages.push({
          role: 'bot',
          content: res.message,
          time: new Date().toISOString(),
        })

        this.suggestions = res.suggestions || []
      } catch (err) {
        this.messages.push({
          role: 'bot',
          content: '网络异常，请稍后重试。',
          time: new Date().toISOString(),
        })
      } finally {
        this.isLoading = false
        this.scrollToBottom()
      }
    },

    formatMessage(text) {
      if (!text) return ''
      return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\n/g, '<br>')
        .replace(/(¥[\d,.]+)/g, '<strong class="price">$1</strong>')
        .replace(/(═+[^═]+═+)/g, '<div class="section-title">$1</div>')
    },

    formatTime(iso) {
      if (!iso) return ''
      const d = new Date(iso)
      return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
    },

    scrollToBottom() {
      this.$nextTick(() => {
        const c = this.$refs.chatContainer
        if (c) c.scrollTop = c.scrollHeight
      })
    },
  },
}
</script>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }

:root {
  --primary: #4f6ef7;
  --primary-light: #eef1ff;
  --bg: #f5f7fa;
  --card: #ffffff;
  --text: #1a1a2e;
  --text-secondary: #6b7280;
  --border: #e5e7eb;
  --user-bubble: #4f6ef7;
  --bot-bubble: #ffffff;
  --radius: 16px;
}

html, body {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
  background: var(--bg);
  color: var(--text);
  -webkit-font-smoothing: antialiased;
}

#app { height: 100%; }

.app {
  display: flex;
  flex-direction: column;
  height: 100%;
  max-width: 480px;
  margin: 0 auto;
  background: var(--bg);
}

/* Header */
.app-header {
  background: var(--primary);
  color: #fff;
  padding: 0 16px;
  height: 56px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  box-shadow: 0 2px 8px rgba(79, 110, 247, 0.3);
  z-index: 10;
}
.header-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}
.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 17px;
  font-weight: 600;
}
.session-info {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  opacity: 0.9;
}
.status-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: #9ca3af;
}
.status-yellow { background: #fbbf24; }
.status-blue { background: #60a5fa; }
.status-green { background: #34d399; }
.status-orange { background: #fb923c; }
.status-gray { background: #9ca3af; }

/* Chat area */
.chat-container {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  scroll-behavior: smooth;
}

/* Welcome */
.welcome {
  text-align: center;
  padding: 40px 20px;
}
.welcome-icon { margin-bottom: 16px; }
.welcome h2 {
  font-size: 20px;
  margin-bottom: 8px;
  color: var(--text);
}
.welcome p {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 24px;
  line-height: 1.6;
}
.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}
.quick-btn {
  padding: 8px 16px;
  border: 1px solid var(--border);
  border-radius: 20px;
  background: var(--card);
  color: var(--text);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}
.quick-btn:hover, .quick-btn:active {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
}

/* Messages */
.messages {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.message {
  display: flex;
  gap: 8px;
  max-width: 88%;
}
.msg-user {
  align-self: flex-end;
  flex-direction: row-reverse;
}
.msg-bot { align-self: flex-start; }
.msg-avatar {
  width: 36px; height: 36px;
  border-radius: 50%;
  background: var(--primary);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.user-avatar { background: #6366f1; }
.msg-bubble {
  padding: 12px 16px;
  border-radius: var(--radius);
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}
.msg-user .msg-bubble {
  background: var(--user-bubble);
  color: #fff;
  border-bottom-right-radius: 4px;
}
.msg-bot .msg-bubble {
  background: var(--bot-bubble);
  color: var(--text);
  border-bottom-left-radius: 4px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.06);
}
.msg-time {
  font-size: 11px;
  color: var(--text-secondary);
  margin-top: 4px;
  padding: 0 4px;
}
.msg-user .msg-time { text-align: right; }

.msg-bubble .price { color: #ef4444; font-weight: 700; }
.msg-bubble .section-title { font-weight: 600; color: var(--primary); margin: 4px 0; }

/* Typing animation */
.typing {
  display: flex;
  gap: 4px;
  padding: 16px 20px;
}
.typing span {
  width: 8px; height: 8px;
  background: #c4c4c4;
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out;
}
.typing span:nth-child(1) { animation-delay: 0s; }
.typing span:nth-child(2) { animation-delay: 0.2s; }
.typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}

/* Suggestions */
.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 0;
}
.suggest-btn {
  padding: 6px 14px;
  border: 1px solid var(--primary);
  border-radius: 16px;
  background: var(--primary-light);
  color: var(--primary);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}
.suggest-btn:hover, .suggest-btn:active {
  background: var(--primary);
  color: #fff;
}

/* Input bar */
.input-bar {
  flex-shrink: 0;
  padding: 12px 16px;
  padding-bottom: max(12px, env(safe-area-inset-bottom));
  background: var(--card);
  border-top: 1px solid var(--border);
}
.input-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
}
.text-input {
  flex: 1;
  height: 42px;
  border: 1px solid var(--border);
  border-radius: 21px;
  padding: 0 16px;
  font-size: 14px;
  outline: none;
  transition: border-color 0.2s;
  background: var(--bg);
}
.text-input:focus { border-color: var(--primary); }
.text-input:disabled { opacity: 0.6; }

.voice-btn, .send-btn {
  width: 42px; height: 42px;
  border-radius: 50%;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s;
  flex-shrink: 0;
}
.voice-btn {
  background: var(--bg);
  color: var(--text-secondary);
}
.voice-btn:hover { background: var(--primary-light); color: var(--primary); }
.voice-btn.recording {
  background: #ef4444;
  color: #fff;
  animation: pulse 1s infinite;
}
@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(239,68,68,0.4); }
  70% { box-shadow: 0 0 0 10px rgba(239,68,68,0); }
  100% { box-shadow: 0 0 0 0 rgba(239,68,68,0); }
}

.recording-wave {
  display: flex;
  gap: 3px;
  align-items: center;
}
.recording-wave span {
  width: 3px;
  background: #fff;
  border-radius: 2px;
  animation: wave 0.6s infinite ease-in-out;
}
.recording-wave span:nth-child(1) { height: 12px; animation-delay: 0s; }
.recording-wave span:nth-child(2) { height: 18px; animation-delay: 0.15s; }
.recording-wave span:nth-child(3) { height: 12px; animation-delay: 0.3s; }
.recording-wave span:nth-child(4) { height: 8px; animation-delay: 0.45s; }
@keyframes wave {
  0%, 100% { transform: scaleY(1); }
  50% { transform: scaleY(0.5); }
}

.send-btn {
  background: var(--primary);
  color: #fff;
}
.send-btn:hover { opacity: 0.9; }
.send-btn:disabled { opacity: 0.4; cursor: not-allowed; }

.recording-hint {
  text-align: center;
  font-size: 12px;
  color: #ef4444;
  margin-top: 8px;
  font-weight: 500;
}

@media (min-width: 481px) {
  .app {
    border-left: 1px solid var(--border);
    border-right: 1px solid var(--border);
    box-shadow: 0 0 20px rgba(0,0,0,0.08);
  }
}
</style>
