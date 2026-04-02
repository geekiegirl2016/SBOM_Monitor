<script setup>
import { ref, onMounted } from 'vue'

const props = defineProps(['currentUser'])
const emit = defineEmits(['close'])

const activeTab = ref('users')
const users = ref([])
const projects = ref([])
const settings = ref({})
const loading = ref(true)
const statusMsg = ref('')

const authorizedFetch = async (url, options = {}) => {
  const token = localStorage.getItem('token')
  options.headers = {
    ...options.headers,
    ...(token ? { 'Authorization': `Bearer ${token}` } : {})
  }
  return fetch(url, options)
}

const loadData = async () => {
  loading.value = true
  try {
    const [uRes, pRes, sRes] = await Promise.all([
      authorizedFetch('/api/users'),
      authorizedFetch('/api/projects'),
      authorizedFetch('/api/settings')
    ])
    
    if (uRes.ok) users.value = await uRes.json()
    if (pRes.ok) projects.value = await pRes.json()
    if (sRes.ok) settings.value = await sRes.json()
  } catch (e) {
    statusMsg.value = 'Failed to load data.'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadData()
})

// --- User Management ---
const newUser = ref({ username: '', password: '', role: 'viewer' })
const createUser = async () => {
  try {
    const res = await authorizedFetch('/api/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(newUser.value)
    })
    if (res.ok) {
      newUser.value = { username: '', password: '', role: 'viewer' }
      statusMsg.value = 'User created successfully.'
      loadData()
    } else {
      const data = await res.json()
      statusMsg.value = data.error || 'Failed to create user.'
    }
  } catch (e) {
    statusMsg.value = 'Network error.'
  }
}

const deleteUser = async (id) => {
  if (!confirm("Are you sure you want to delete this user?")) return
  try {
    const res = await authorizedFetch(`/api/users/${id}`, { method: 'DELETE' })
    if (res.ok) {
      statusMsg.value = 'User deleted.'
      loadData()
    } else {
      statusMsg.value = 'Failed to delete user.'
    }
  } catch (e) {
    statusMsg.value = 'Network error.'
  }
}

// --- Project Management ---
const deleteProject = async (id) => {
  if (!confirm("Are you sure you want to completely destroy this pipeline and its history?")) return
  try {
    const res = await authorizedFetch(`/api/projects/${id}`, { method: 'DELETE' })
    if (res.ok) {
      statusMsg.value = 'Pipeline destroyed.'
      loadData()
    }
  } catch (e) {
    statusMsg.value = 'Network error.'
  }
}

const updateProjectOwner = async (project, owner_user_id) => {
  try {
    const res = await authorizedFetch(`/api/projects/${project.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      // Keep existing settings, just update the owner
      body: JSON.stringify({ 
        owner_name: project.owner_name,
        owner_email: project.owner_email,
        alert_preferences: project.alert_preferences,
        owner_user_id: owner_user_id 
      })
    })
    if (res.ok) statusMsg.value = 'Project owner updated.'
  } catch(e) {
    statusMsg.value = 'Failed to update project owner.'
  }
}

// --- Global Settings Management ---
const saveSettings = async () => {
  try {
    const res = await authorizedFetch('/api/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings.value)
    })
    if (res.ok) {
      statusMsg.value = 'Global settings saved successfully. Please refresh the page to apply banners.'
    }
  } catch (e) {
    statusMsg.value = 'Failed to save settings.'
  }
}
</script>

<template>
  <div class="admin-panel glass-panel">
    <div class="admin-header">
      <h2>Administration Console</h2>
      <button @click="$emit('close')" class="btn secondary">Close Control Panel</button>
    </div>

    <div class="tabs">
      <button :class="{ active: activeTab === 'users' }" @click="activeTab = 'users'">User Access</button>
      <button :class="{ active: activeTab === 'projects' }" @click="activeTab = 'projects'">Pipelines</button>
      <button :class="{ active: activeTab === 'settings' }" @click="activeTab = 'settings'">Global Settings</button>
    </div>

    <div v-if="statusMsg" class="status-msg" @click="statusMsg = ''">{{ statusMsg }}</div>

    <div v-if="loading" class="loading">Loading configurations...</div>

    <!-- USERS TAB -->
    <div v-else-if="activeTab === 'users'" class="tab-content">
      <div class="section-card">
        <h3>Create Identity</h3>
        <form @submit.prevent="createUser" class="inline-form">
          <input v-model="newUser.username" placeholder="Username" required />
          <input v-model="newUser.password" placeholder="Password" type="password" required />
          <select v-model="newUser.role">
            <option value="viewer">Viewer</option>
            <option value="admin">Administrator</option>
          </select>
          <button type="submit" class="btn primary">Provision User</button>
        </form>
      </div>

      <div class="section-card">
        <h3>Active Identities</h3>
        <table class="data-table">
          <thead>
            <tr>
              <th>ID</th><th>Username</th><th>Role</th><th>Auth Strategy</th><th>PKI Cert</th><th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td>{{ u.id }}</td>
              <td>{{ u.username }}</td>
              <td><span class="role-badge" :class="u.role">{{ u.role }}</span></td>
              <td>{{ u.auth_provider }}</td>
              <td>{{ u.pki_edipi || 'none' }}</td>
              <td>
                <button v-if="u.id !== currentUser.id" @click="deleteUser(u.id)" class="btn danger">Revoke</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- PROJECTS TAB -->
    <div v-else-if="activeTab === 'projects'" class="tab-content">
      <div class="section-card">
        <h3>Pipeline Registrations</h3>
        <table class="data-table">
          <thead>
            <tr>
              <th>ID</th><th>Pipeline Name</th><th>Last Scan</th><th>Security Owner</th><th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in projects" :key="p.id">
              <td>{{ p.id }}</td>
              <td>{{ p.name }}</td>
              <td>{{ new Date(p.last_updated).toLocaleString() }}</td>
              <td>
                <select :value="p.owner_user_id || ''" @change="e => updateProjectOwner(p, e.target.value)">
                  <option value="">Unassigned</option>
                  <option v-for="u in users" :key="u.id" :value="u.id">{{ u.username }}</option>
                </select>
              </td>
              <td>
                <button @click="deleteProject(p.id)" class="btn danger">Destroy Base</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- SETTINGS TAB -->
    <div v-else-if="activeTab === 'settings'" class="tab-content">
      <div class="section-card">
        <h3>Platform Authentication</h3>
        <div class="form-grid">
          <label class="toggle-row">
            <span>Local DB Auth enabled</span>
            <input type="checkbox" v-model="settings.local_auth_enabled" true-value="true" false-value="false" />
          </label>
          <label class="toggle-row">
            <span>SAML/SSO Auth enabled</span>
            <input type="checkbox" v-model="settings.saml_enabled" true-value="true" false-value="false" />
          </label>
          <label class="toggle-row">
            <span>DoD PKI/CAC Auth enabled</span>
            <input type="checkbox" v-model="settings.cac_enabled" true-value="true" false-value="false" />
          </label>
        </div>
      </div>

      <div class="section-card">
        <h3>Global Banners</h3>
        <div class="form-grid">
          <div class="input-row">
            <label>Classification Banner Title</label>
            <input v-model="settings.banner_text" placeholder="e.g. UNCLASSIFIED" />
          </div>
          <div class="input-row">
            <label>Classification Color (Hex)</label>
            <input v-model="settings.banner_color" type="color" />
          </div>
        </div>
      </div>

      <div class="section-card">
        <h3>Alerting Webhook Integrations</h3>
        <p class="description">Vulnerabilities explicitly configured with 'webhook' will POST a JSON payload to this endpoint.</p>
        <div class="form-grid">
          <div class="input-row">
            <label>Extensible Webhook URL</label>
            <input v-model="settings.webhook_url" placeholder="https://api.yourdomain.com/v1/alerts" class="full-width" />
          </div>
          <div class="input-row">
            <label>Custom Inject Headers (JSON format)</label>
            <textarea v-model="settings.webhook_headers" rows="3" class="full-width"></textarea>
          </div>
        </div>
      </div>

      <div class="section-card">
        <h3>Registry Integrations (Harbor)</h3>
        <p class="description">Native OCI Synchronization. If enabled, the engine will query Harbor directly for SBOMs on a 15-minute cron schedule, entirely bypassing the unsecure CI/CD pipelines.</p>
        <div class="form-grid">
          <label class="toggle-row">
            <span>Harbor Synchronization Enabled</span>
            <input type="checkbox" v-model="settings.harbor_sync_enabled" true-value="true" false-value="false" />
          </label>
          <div class="input-row">
            <label>Harbor Base API URL</label>
            <input v-model="settings.harbor_url" placeholder="https://harbor.internal.mil" class="full-width" />
          </div>
          <div class="input-row" style="flex-direction: row; gap: 1rem;">
            <div style="flex: 1">
              <label>Service Account User</label>
              <input v-model="settings.harbor_user" placeholder="robot$monitor" class="full-width" />
            </div>
            <div style="flex: 1">
              <label>Service Account Secret</label>
              <input type="password" v-model="settings.harbor_pass" class="full-width" />
            </div>
          </div>
        </div>
      </div>

      <div class="action-footer">
        <button @click="saveSettings" class="btn primary large">Finalize Configuration Changes</button>
      </div>
    </div>

  </div>
</template>

<style scoped>
.admin-panel {
  display: flex;
  flex-direction: column;
  padding: 2rem;
  overflow-y: auto;
  gap: 1.5rem;
  flex: 1;
}

.admin-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--border-light);
  padding-bottom: 1rem;
}

.tabs {
  display: flex;
  gap: 1rem;
}

.tabs button {
  background: transparent;
  color: var(--text-muted);
  border: none;
  font-size: 1.1rem;
  padding: 0.5rem 1rem;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: all 0.2s;
}

.tabs button.active {
  color: var(--accent-blue);
  border-bottom-color: var(--accent-blue);
}

.tab-content {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.section-card {
  background: rgba(0, 0, 0, 0.2);
  padding: 1.5rem;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.05);
}

.section-card h3 {
  margin-top: 0;
  margin-bottom: 1rem;
  color: white;
  font-size: 1.1rem;
}

.inline-form {
  display: flex;
  gap: 1rem;
  align-items: center;
}

.inline-form input, .inline-form select {
  padding: 0.5rem;
  background: rgba(255,255,255,0.05);
  border: 1px solid var(--border-light);
  color: white;
  border-radius: 4px;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
}

.data-table th, .data-table td {
  text-align: left;
  padding: 0.75rem;
  border-bottom: 1px solid var(--border-light);
}

.data-table th {
  color: var(--text-muted);
  font-weight: 500;
  font-size: 0.9rem;
}

.role-badge {
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: bold;
}
.role-badge.admin { background: rgba(239, 68, 68, 0.2); color: #ef4444; }
.role-badge.viewer { background: rgba(16, 185, 129, 0.2); color: #10b981; }

.btn {
  padding: 0.5rem 1rem;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.2s;
}
.btn.primary { background: var(--accent-blue); color: white; }
.btn.primary.large { padding: 1rem 2rem; font-size: 1.1rem; }
.btn.secondary { background: rgba(255,255,255,0.1); color: white; }
.btn.danger { background: rgba(239, 68, 68, 0.2); color: #ef4444; border: 1px solid rgba(239,68,68,0.5); }
.btn.danger:hover { background: rgba(239, 68, 68, 0.4); }

.status-msg {
  background: rgba(16, 185, 129, 0.1);
  color: #10b981;
  border: 1px solid rgba(16,185,129,0.3);
  padding: 0.75rem;
  border-radius: 4px;
  text-align: center;
  cursor: pointer;
}

.form-grid {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.toggle-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.5rem;
  background: rgba(255,255,255,0.02);
  border-radius: 4px;
}

.input-row {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.input-row label { color: var(--text-muted); font-size: 0.9rem; }
.full-width { width: 100%; background: rgba(255,255,255,0.05); border: 1px solid var(--border-light); color: white; padding: 0.75rem; border-radius: 4px; }
.description { color: var(--text-muted); font-size: 0.9rem; margin-bottom: 1rem; }
.action-footer { margin-top: 1rem; display: flex; justify-content: flex-end; }
</style>
