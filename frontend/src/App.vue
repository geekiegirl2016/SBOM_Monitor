<script setup>
import { ref, onMounted } from 'vue'
import ProjectList from './components/ProjectList.vue'
import VulnerabilityGrid from './components/VulnerabilityGrid.vue'
import LoginForm from './components/LoginForm.vue'
import AdminPanel from './components/AdminPanel.vue'

const showAdminPanel = ref(false)
const showPasswordModal = ref(false)
const pwdData = ref({ old_password: '', new_password: '', confirm: '' })
const pwdMsg = ref('')

const projects = ref([])
const selectedProject = ref(null)
const loading = ref(true)
const config = ref({})
const currentUser = ref(null)

const checkAuth = () => {
  const token = localStorage.getItem('token')
  const user = localStorage.getItem('user')
  if (token && user) {
    currentUser.value = JSON.parse(user)
  }
}

const logout = () => {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  currentUser.value = null
  showAdminPanel.value = false
}

const changePassword = async () => {
  if (pwdData.value.new_password !== pwdData.value.confirm) {
    pwdMsg.value = "New passwords explicitly do not match."
    return
  }
  
  try {
    const token = localStorage.getItem('token')
    const res = await fetch('/api/users/password', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({ 
        old_password: pwdData.value.old_password, 
        new_password: pwdData.value.new_password 
      })
    })
    
    if (res.ok) {
      alert("Password Cryptographically Rotated! Please log in again.")
      showPasswordModal.value = false
      pwdData.value = { old_password: '', new_password: '', confirm: '' }
      pwdMsg.value = ''
      logout() // Forced logout to assert verification
    } else {
      const data = await res.json()
      pwdMsg.value = data.error || "Failed to update password."
    }
  } catch(e) {
    pwdMsg.value = "Network constraint error."
  }
}

const authorizedFetch = async (url, options = {}) => {
  const token = localStorage.getItem('token')
  options.headers = {
    ...options.headers,
    ...(token ? { 'Authorization': `Bearer ${token}` } : {})
  }
  const res = await fetch(url, options)
  if (res.status === 401 || res.status === 403) {
    logout()
  }
  return res
}

const fetchProjects = async () => {
  try {
    const res = await authorizedFetch('/api/projects')
    if (res.ok) {
        projects.value = await res.json()
    }
    loading.value = false
  } catch (e) {
    console.error("Failed to load projects", e)
    loading.value = false
  }
}

const selectProject = async (id) => {
  try {
    const res = await authorizedFetch(`/api/projects/${id}`)
    if (res.ok) {
      selectedProject.value = await res.json()
    }
  } catch (e) {
    console.error("Failed to fetch project details", e)
  }
}

const loadConfig = async () => {
  try {
    const res = await fetch('/api/config')
    if (res.ok) {
      config.value = await res.json()
    }
  } catch(e) {
    console.error("Failed to fetch config", e)
  }
}

onMounted(async () => {
  await loadConfig()
  checkAuth()
  if (currentUser.value) {
    fetchProjects()
  } else {
    loading.value = false
  }
})

const handleLoginSuccess = () => {
  checkAuth()
  fetchProjects()
}
</script>

<template>
  <div class="layout">
    <div v-if="config.banner_text" class="global-banner" :style="{ backgroundColor: config.banner_color }">
      {{ config.banner_text }}
    </div>

    <header class="app-header glass-panel">
      <div class="brand">
        <div class="logo-glow"></div>
        <h1>SBOM Monitoring</h1>
      </div>
      <div class="status-group">
        <button v-if="currentUser?.role === 'admin'" @click="showAdminPanel = true" class="btn-icon outline">⚡ Admin console</button>
        <div class="status-badge" v-if="!loading && currentUser">
          <span class="dot"></span> Active Monitoring
        </div>
        <div class="user-badge" v-if="currentUser">
          <span class="icon">👤</span> {{ currentUser.username }} ({{ currentUser.role }})
          <button @click="showPasswordModal = true" class="btn-icon outline" style="margin: 0 0.5rem">Change Password</button>
          <button @click="logout" class="logout-btn">Log out</button>
        </div>
      </div>
    </header>

    <main class="main-content" v-if="currentUser && showAdminPanel">
      <AdminPanel :currentUser="currentUser" @close="showAdminPanel = false; fetchProjects()" />
    </main>

    <main class="main-content" v-else-if="currentUser">
      <aside class="sidebar">
        <h2 class="section-title">Pipelines</h2>
        <div v-if="loading" class="loading">Loading...</div>
        <ProjectList 
          v-else 
          :projects="projects" 
          :selectedId="selectedProject?.id"
          @select="selectProject" 
        />
        <div class="sidebar-footer" style="padding: 1rem;">
          <a href="/api/docs" target="_blank" class="btn-icon outline" style="text-decoration: none; text-align: center; display: block;">
            📖 API Documentation
          </a>
        </div>
      </aside>

      <section class="dashboard">
        <div v-if="!selectedProject" class="empty-state glass-panel">
          <div class="icon">🛡️</div>
          <h2>Select a Pipeline</h2>
          <p>Choose a project from the sidebar to view its vulnerability matrix.</p>
        </div>
        <VulnerabilityGrid v-else :project="selectedProject" :role="currentUser?.role" @refresh="selectProject(selectedProject.id)" />
      </section>
    </main>

    <!-- Password Rotation Modal Overlay -->
    <div v-if="showPasswordModal" class="modal-overlay">
      <div class="modal-content glass-panel">
        <h3>Rotate Your Security Key</h3>
        <p v-if="pwdMsg" style="color: #ef4444; font-size: 0.9rem; margin-bottom: 1rem;">{{ pwdMsg }}</p>
        
        <form @submit.prevent="changePassword" style="display: flex; flex-direction: column; gap: 1rem;">
          <div>
            <label style="color: var(--text-muted); font-size: 0.9rem;">Current Verification Key</label>
            <input type="password" v-model="pwdData.old_password" required style="width: 100%; padding: 0.5rem; background: rgba(255,255,255,0.05); border: 1px solid var(--border-light); color: white; border-radius: 4px; margin-top: 0.25rem;" />
          </div>
          <div>
            <label style="color: var(--text-muted); font-size: 0.9rem;">New Cryptographic Key</label>
            <input type="password" v-model="pwdData.new_password" required style="width: 100%; padding: 0.5rem; background: rgba(255,255,255,0.05); border: 1px solid var(--border-light); color: white; border-radius: 4px; margin-top: 0.25rem;" />
          </div>
          <div>
            <label style="color: var(--text-muted); font-size: 0.9rem;">Confirm New Key</label>
            <input type="password" v-model="pwdData.confirm" required style="width: 100%; padding: 0.5rem; background: rgba(255,255,255,0.05); border: 1px solid var(--border-light); color: white; border-radius: 4px; margin-top: 0.25rem;" />
          </div>
          
          <div style="display: flex; gap: 1rem; justify-content: flex-end; margin-top: 1rem;">
            <button type="button" @click="showPasswordModal = false; pwdMsg = ''" class="btn-icon outline">Cancel</button>
            <button type="submit" class="btn primary" style="background: var(--accent-blue); border: none; color: white; padding: 0.5rem 1rem; border-radius: 4px; cursor: pointer;">Execute Rotation</button>
          </div>
        </form>
      </div>
    </div>

    <main class="main-content center-login" v-else-if="!loading">
      <LoginForm :config="config" @login-success="handleLoginSuccess" />
    </main>
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  flex-direction: column;
  height: 100vh;
  padding: 1rem;
  gap: 1rem;
}

.app-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 2rem;
  border-radius: 20px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.logo-glow {
  width: 12px;
  height: 12px;
  background: var(--accent-blue);
  border-radius: 50%;
  box-shadow: 0 0 15px var(--accent-glow), 0 0 30px var(--accent-glow);
  animation: pulse 2s infinite ease-in-out;
}

h1 {
  font-size: 1.25rem;
  font-weight: 600;
  letter-spacing: 0.5px;
}

.status-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.85rem;
  background: rgba(16, 185, 129, 0.1);
  color: #10b981;
  padding: 4px 12px;
  border-radius: 20px;
  border: 1px solid rgba(16, 185, 129, 0.2);
}

.status-badge .dot {
  width: 6px;
  height: 6px;
  background: #10b981;
  border-radius: 50%;
  box-shadow: 0 0 8px #10b981;
}

.main-content {
  display: flex;
  gap: 1rem;
  flex: 1;
  overflow: hidden;
}

.sidebar {
  width: 320px;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.section-title {
  font-size: 0.9rem;
  text-transform: uppercase;
  letter-spacing: 1px;
  color: var(--text-muted);
  padding-left: 0.5rem;
}

.dashboard {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  color: var(--text-muted);
}

.empty-state .icon {
  font-size: 3rem;
  opacity: 0.8;
  filter: drop-shadow(0 0 20px rgba(255,255,255,0.1));
}

@keyframes pulse {
  0% { transform: scale(0.95); opacity: 0.8; }
  50% { transform: scale(1.1); opacity: 1; }
  100% { transform: scale(0.95); opacity: 0.8; }
}

.global-banner {
  text-align: center;
  padding: 0.25rem;
  font-size: 0.85rem;
  font-weight: bold;
  color: white;
  letter-spacing: 1px;
  text-transform: uppercase;
  border-radius: 4px;
}

.status-group {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.user-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.85rem;
  color: var(--text-muted);
}

.logout-btn {
  background: transparent;
  border: 1px solid rgba(255,255,255,0.1);
  color: white;
  padding: 4px 12px;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.2s;
}

.logout-btn:hover {
  background: rgba(239, 68, 68, 0.2);
  border-color: rgba(239, 68, 68, 0.4);
}

.btn-icon.outline {
  background: transparent;
  border: 1px solid rgba(255, 255, 255, 0.2);
  color: white;
  padding: 6px 14px;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.2s;
  font-size: 0.9rem;
}

.btn-icon.outline:hover {
  background: rgba(255, 255, 255, 0.1);
}

.modal-overlay {
  position: fixed;
  top: 0; left: 0; width: 100%; height: 100%;
  background: rgba(0, 0, 0, 0.6);
  backdrop-filter: blur(4px);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal-content {
  background: rgba(15, 23, 42, 0.95);
  padding: 2rem;
  border-radius: 12px;
  width: 100%;
  max-width: 400px;
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.center-login {
  align-items: center;
  justify-content: center;
}
</style>
