<script setup>
defineProps({
  projects: Array,
  selectedId: Number
})

defineEmits(['select'])
</script>

<template>
  <div class="project-list glass-panel">
    <div 
      v-for="project in projects" 
      :key="project.id"
      class="project-item"
      :class="{ active: selectedId === project.id }"
      @click="$emit('select', project.id)"
    >
      <div class="meta">
        <h3>{{ project.name }}</h3>
        <span class="date">{{ new Date(project.last_updated).toLocaleString() }}</span>
      </div>
      <div class="badges">
        <span class="vuln-badge" :class="{ 'has-vulns': project.vuln_count > 0 }">
          {{ project.vuln_count }} Vulns
        </span>
      </div>
    </div>
    
    <div v-if="projects.length === 0" class="empty">
      No pipelines registered.
    </div>
  </div>
</template>

<style scoped>
.project-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 1rem;
  overflow-y: auto;
  border-radius: 20px;
  height: 100%;
}

.project-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid transparent;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.project-item:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.1);
}

.project-item.active {
  background: rgba(59, 130, 246, 0.15);
  border-color: rgba(59, 130, 246, 0.3);
  box-shadow: 0 0 20px rgba(59, 130, 246, 0.1) inset;
}

.meta h3 {
  font-size: 1rem;
  font-weight: 500;
  margin-bottom: 4px;
}

.meta .date {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.vuln-badge {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 4px 8px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.1);
  color: var(--text-muted);
}

.vuln-badge.has-vulns {
  background: rgba(239, 68, 68, 0.2);
  color: #ef4444;
  border: 1px solid rgba(239, 68, 68, 0.3);
  box-shadow: 0 0 10px rgba(239, 68, 68, 0.1);
}

.empty {
  text-align: center;
  color: var(--text-muted);
  font-size: 0.9rem;
  padding: 2rem 0;
}
</style>
