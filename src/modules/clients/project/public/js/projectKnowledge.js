import { D } from '/project/js/projectDOM.js';
import { getProjectKnowledge, saveProjectKnowledge } from '/project/js/projectManager.js';

// функция для открытия modal с источниками (frontend должен запрашивать /knowledge/list для отображения всех источников)
export async function openProjectKnowledgeModal(projectId, modalEl) {
    if (!modalEl) return;
    try {
        const resp = await fetch('/knowledge/list');
        const data = await resp.json();
        const sources = data?.sources || [];
        // render sources as checkboxes/pills in modalEl
        // load project selection
        const pk = await getProjectKnowledge(projectId);
        const selected = Array.isArray(pk?.knowledge_active) ? pk.knowledge_active : [];
        const mode = pk?.knowledge_mode || 'pinned';

        // render UI: selector for mode (all / pinned / selected)
        // if mode === 'selected' show checkboxes with source.selected = selected.includes(source_id)
        // on Save -> call saveProjectKnowledge(projectId, mode, selectedArray)
        // keep it compact — reuse CSS classes 'pill' and logic from projectTools.js
    } catch (e) {
        console.error('openProjectKnowledgeModal failed', e);
    }
}
