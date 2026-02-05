<script setup>
import { ref } from 'vue'
import { API_BASE } from './utils_api_base'


const emit = defineEmits(['verified', 'close'])
const props = defineProps({
  action: {
    type: String,
    required: true,
    default: 'critical_operation'
  },
  actionTitle: {
    type: String,
    default: 'Verify Action'
  },
  actionDescription: {
    type: String,
    default: 'This is a critical operation that requires verification.'
  }
})

const verificationCode = ref('')
const requesting = ref(false)
const verifying = ref(false)
const codeRequested = ref(false)
const codeHint = ref('')
const expiresIn = ref(0)
const errorMessage = ref('')

// 请求验证码
const requestCode = async () => {
  requesting.value = true
  errorMessage.value = ''
  const token = localStorage.getItem('token')
  
  try {
    const res = await fetch(`${API_BASE}/api/request-2fa-code`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        action: props.action
      })
    })
    
    if (!res.ok) {
      const err = await res.json()
      throw new Error(err.detail || 'Failed to request verification code')
    }
    
    const data = await res.json()
    codeRequested.value = true
    codeHint.value = data.code_hint || ''
    expiresIn.value = data.expires_in || 600
    
    // 倒计时
    const interval = setInterval(() => {
      expiresIn.value--
      if (expiresIn.value <= 0) {
        clearInterval(interval)
        codeRequested.value = false
      }
    }, 1000)
  } catch (e) {
    errorMessage.value = e.message
  } finally {
    requesting.value = false
  }
}

// 验证验证码
const verifyCode = async () => {
  if (!verificationCode.value || verificationCode.value.length !== 6) {
    errorMessage.value = 'Please enter a 6-digit code'
    return
  }
  
  verifying.value = true
  errorMessage.value = ''
  const token = localStorage.getItem('token')
  
  try {
    const res = await fetch(`${API_BASE}/api/verify-2fa-code`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        code: verificationCode.value,
        action: props.action
      })
    })
    
    if (!res.ok) {
      const err = await res.json()
      throw new Error(err.detail || 'Verification failed')
    }
    
    const data = await res.json()
    emit('verified', verificationCode.value)
  } catch (e) {
    errorMessage.value = e.message
  } finally {
    verifying.value = false
  }
}

const formatTime = (seconds) => {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins}:${secs.toString().padStart(2, '0')}`
}
</script>

<template>
  <div class="verification-modal-overlay" @click="emit('close')">
    <div class="verification-card" @click.stop>
      <div class="modal-header">
        <h2>🔐 {{ actionTitle }}</h2>
        <button class="btn-close" @click="emit('close')">×</button>
      </div>

      <div class="modal-body">
        <div class="info-section">
          <p class="description">{{ actionDescription }}</p>
          <p class="hint">For security, we need to verify your identity with a 6-digit code.</p>
        </div>

        <div v-if="!codeRequested" class="request-section">
          <button 
            @click="requestCode" 
            :disabled="requesting"
            class="btn-request"
          >
            {{ requesting ? 'Sending...' : '📧 Send Verification Code' }}
          </button>
          <p class="note">A 6-digit code will be sent to your registered email.</p>
        </div>

        <div v-else class="verify-section">
          <div class="code-sent">
            <span class="icon">✅</span>
            <p>Code sent! Hint: <strong>{{ codeHint }}</strong></p>
            <p class="timer">Expires in: {{ formatTime(expiresIn) }}</p>
          </div>

          <div class="input-group">
            <label>Enter 6-Digit Code:</label>
            <input 
              v-model="verificationCode" 
              type="text" 
              maxlength="6"
              placeholder="000000"
              class="code-input"
              @keyup.enter="verifyCode"
            />
          </div>

          <div class="action-buttons">
            <button 
              @click="verifyCode" 
              :disabled="verifying || verificationCode.length !== 6"
              class="btn-verify"
            >
              {{ verifying ? 'Verifying...' : '✓ Verify & Continue' }}
            </button>
            <button @click="requestCode" class="btn-resend">
              ↻ Resend Code
            </button>
          </div>
        </div>

        <div v-if="errorMessage" class="error-message">
          ⚠️ {{ errorMessage }}
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.verification-modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.75);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 2000;
  padding: 20px;
}

.verification-card {
  background: white;
  width: 100%;
  max-width: 500px;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.2);
}

.modal-header {
  padding: 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.modal-header h2 {
  margin: 0;
  font-size: 1.3rem;
}

.btn-close {
  background: none;
  border: none;
  color: white;
  font-size: 2rem;
  cursor: pointer;
  line-height: 1;
  opacity: 0.8;
}

.btn-close:hover {
  opacity: 1;
}

.modal-body {
  padding: 30px;
}

.info-section {
  margin-bottom: 25px;
}

.description {
  font-size: 1rem;
  color: #2c3e50;
  margin-bottom: 10px;
  font-weight: 500;
}

.hint {
  font-size: 0.9rem;
  color: #7f8c8d;
}

.request-section {
  text-align: center;
}

.btn-request {
  width: 100%;
  padding: 15px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.2s;
  margin-bottom: 10px;
}

.btn-request:hover:not(:disabled) {
  transform: translateY(-2px);
}

.btn-request:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.note {
  font-size: 0.85rem;
  color: #95a5a6;
}

.verify-section {
  animation: slideIn 0.3s ease;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.code-sent {
  background: #d4edda;
  padding: 15px;
  border-radius: 8px;
  text-align: center;
  margin-bottom: 20px;
  border: 2px solid #28a745;
}

.code-sent .icon {
  font-size: 2rem;
  display: block;
  margin-bottom: 10px;
}

.code-sent p {
  margin: 5px 0;
  color: #155724;
}

.timer {
  font-weight: 700;
  font-size: 1.1rem;
}

.input-group {
  margin-bottom: 20px;
}

.input-group label {
  display: block;
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 8px;
}

.code-input {
  width: 100%;
  padding: 15px;
  font-size: 1.5rem;
  text-align: center;
  border: 2px solid #ddd;
  border-radius: 8px;
  font-family: 'Courier New', monospace;
  letter-spacing: 8px;
  box-sizing: border-box;
}

.code-input:focus {
  outline: none;
  border-color: #667eea;
}

.action-buttons {
  display: flex;
  gap: 10px;
}

.btn-verify {
  flex: 2;
  padding: 15px;
  background: #28a745;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-verify:hover:not(:disabled) {
  background: #218838;
}

.btn-verify:disabled {
  background: #ccc;
  cursor: not-allowed;
}

.btn-resend {
  flex: 1;
  padding: 15px;
  background: #f8f9fa;
  color: #495057;
  border: 1px solid #dee2e6;
  border-radius: 8px;
  font-size: 0.9rem;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-resend:hover {
  background: #e9ecef;
}

.error-message {
  margin-top: 15px;
  padding: 12px;
  background: #f8d7da;
  color: #721c24;
  border: 1px solid #f5c6cb;
  border-radius: 6px;
  text-align: center;
}

@media (max-width: 768px) {
  .verification-card {
    max-width: 95vw;
  }
  
  .modal-body {
    padding: 20px;
  }
  
  .action-buttons {
    flex-direction: column;
  }
}
</style>
