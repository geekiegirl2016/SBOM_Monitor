<script setup>
import { ref } from 'vue'

const props = defineProps(['config'])
const emit = defineEmits(['login-success'])

const username = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

const loginLocal = async () => {
  error.value = ''
  loading.value = true
  try {
    const res = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: username.value, password: password.value })
    })
    const data = await res.json()
    if (res.ok) {
      localStorage.setItem('token', data.token)
      localStorage.setItem('user', JSON.stringify(data.user))
      emit('login-success')
    } else {
      error.value = data.error || 'Login failed'
    }
  } catch (e) {
    error.value = 'Network error'
  } finally {
    loading.value = false
  }
}

const loginCac = async () => {
  error.value = ''
  try {
    const res = await fetch('/api/cac-login', { method: 'POST' })
    const data = await res.json()
    if (res.ok) {
      localStorage.setItem('token', data.token)
      localStorage.setItem('user', JSON.stringify(data.user))
      emit('login-success')
    } else {
      error.value = data.error || 'CAC Login failed'
    }
  } catch (e) {
    error.value = 'Network error'
  }
}
</script>

<template>
  <div class="login-container glass-panel">
    <h2>Access Required</h2>
    <p class="subtitle">Please authenticate to continue</p>
    
    <div v-if="error" class="error-msg">{{ error }}</div>

    <form @submit.prevent="loginLocal" v-if="config.local_auth_enabled" class="login-form">
      <div class="form-group">
        <label>Username</label>
        <input v-model="username" type="text" required />
      </div>
      <div class="form-group">
        <label>Password</label>
        <input v-model="password" type="password" required />
      </div>
      <button type="submit" class="btn primary" :disabled="loading">
        {{ loading ? 'Authenticating...' : 'Sign In' }}
      </button>
    </form>

    <div class="divider" v-if="config.local_auth_enabled && (config.cac_enabled || config.saml_enabled)">
      <span>OR</span>
    </div>

    <div class="sso-options">
      <button v-if="config.cac_enabled" @click="loginCac" class="btn secondary">
        💳 Login with SmartCard (CAC/PIV)
      </button>
      
      <button v-if="config.saml_enabled" class="btn secondary">
        🌐 Enterprise SSO (SAML)
      </button>
    </div>
  </div>
</template>

<style scoped>
.login-container {
  width: 100%;
  max-width: 400px;
  padding: 2rem;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

h2 {
  text-align: center;
  font-size: 1.5rem;
  margin-bottom: 0.25rem;
}

.subtitle {
  text-align: center;
  color: var(--text-muted);
  font-size: 0.9rem;
}

.error-msg {
  background: rgba(239, 68, 68, 0.1);
  color: #ef4444;
  border: 1px solid rgba(239, 68, 68, 0.3);
  padding: 0.75rem;
  border-radius: 4px;
  text-align: center;
  font-size: 0.9rem;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

label {
  font-size: 0.85rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 1px;
}

input {
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid var(--border-light);
  color: white;
  padding: 0.75rem;
  border-radius: 4px;
  font-family: inherit;
  transition: border-color 0.2s;
}

input:focus {
  outline: none;
  border-color: var(--accent-blue);
}

.btn {
  padding: 0.75rem;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-family: inherit;
  font-weight: 600;
  transition: all 0.2s;
}

.btn.primary {
  background: var(--accent-blue);
  color: white;
}

.btn.primary:hover:not(:disabled) {
  filter: brightness(1.2);
  box-shadow: 0 0 15px var(--accent-glow);
}

.btn.primary:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.btn.secondary {
  background: rgba(255, 255, 255, 0.1);
  color: white;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.btn.secondary:hover {
  background: rgba(255, 255, 255, 0.2);
}

.divider {
  display: flex;
  align-items: center;
  text-align: center;
  color: var(--text-muted);
  font-size: 0.85rem;
}

.divider::before, .divider::after {
  content: '';
  flex: 1;
  border-bottom: 1px solid var(--border-light);
}

.divider span {
  padding: 0 10px;
}

.sso-options {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
</style>
