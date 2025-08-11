// sortable-manager.js
import Sortable from '/mixlink/basic/js/sortableLib.js';

const instances = new Map();

export function createSortable(key, container, options = {}) {
    if (!container) throw new Error('createSortable: container required');
    
    // если уже есть - уничтожаем
    destroySortable(key);

    const defaults = {
        animation: 150,
        handle: '.drag-handle',
        // здесь можно добавить общие опции по умолчанию
    };
    const opts = Object.assign({}, defaults, options);
    const inst = Sortable.create(container, opts);
    instances.set(key, inst);
    return inst;
}

export function getSortable(key) {
    return instances.get(key) || null;
}

export function destroySortable(key) {
    const inst = instances.get(key);
    if (inst) {
        try { inst.destroy(); } catch (e) { console.warn('destroySortable error', e); }
        instances.delete(key);
    }
}

export function destroyAll() {
    for (const key of Array.from(instances.keys())) destroySortable(key);
}
