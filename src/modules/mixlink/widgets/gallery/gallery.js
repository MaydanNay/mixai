import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveGallery } from '/mixlink/widgets/block/siteManager.js'; // добавим экспорт ниже
import Sortable from '/mixlink/basic/js/sortable-loader.js'; // можно использовать CDN Sortable, у вас уже подключён в main

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('.widget-container');
    const modal = document.getElementById('modal-gallery');
    if (!modal) return;

    const form = document.getElementById('gallery-form');
    const fileInput = document.getElementById('gallery-files-input');
    const addFilesBtn = document.getElementById('gallery-add-files');
    const previews = document.getElementById('gallery-previews');
    const existingImagesInput = document.getElementById('gallery-existing-images');
    const blockIdInput = document.getElementById('gallery-block-id');
    const saveBtn = document.getElementById('save-gallery-button');
    const deleteBtn = document.getElementById('delete-gallery-button');

    let controller = new AbortController();
    let isSaving = false;

    // Стейт для превью: { id?, url?, file?, isNew:bool, isCover:bool, tempId }
    let images = [];

    function resetForm() {
        controller = new AbortController();
        images = [];
        previews.innerHTML = '';
        existingImagesInput.value = '[]';
        blockIdInput.value = '';
        deleteBtn.style.display = 'none';
    }

    function makePreviewCard(item) {
        const card = document.createElement('div');
        card.className = 'gallery-item';
        card.dataset.tempId = item.tempId;
        if (item.isCover) card.classList.add('is-cover');

        const img = document.createElement('img');
        img.src = item.url;
        card.appendChild(img);

        const drag = document.createElement('div');
        drag.className = 'drag-handle';
        drag.textContent = '⋮⋮';
        card.appendChild(drag);

        const actions = document.createElement('div');
        actions.className = 'item-actions';

        const star = document.createElement('button');
        star.type = 'button';
        star.className = 'star';
        star.title = 'Сделать основным';
        star.innerHTML = item.isCover ? '★' : '☆';
        star.addEventListener('click', () => {
            images.forEach(i => i.isCover = (i.tempId === item.tempId));
            renderPreviews();
        });

        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'remove';
        remove.title = 'Удалить';
        remove.textContent = '✖';
        remove.addEventListener('click', () => {
            images = images.filter(i => i.tempId !== item.tempId);
            renderPreviews();
        });

        actions.appendChild(star);
        actions.appendChild(remove);
        card.appendChild(actions);

        if (item.isNew) {
            const nb = document.createElement('div');
            nb.className = 'new-badge';
            nb.textContent = 'Новый';
            card.appendChild(nb);
        }

        return card;
    }

    function renderPreviews() {
        previews.innerHTML = '';
        images.forEach(item => {
            previews.appendChild(makePreviewCard(item));
        });

        // (re)инициализируем Sortable
        Sortable.create(previews, {
            animation: 200,
            handle: '.drag-handle',
            onEnd: () => {
                const order = Array.from(previews.children).map(c => c.dataset.tempId);
                images = order.map(id => images.find(i => i.tempId === id));
            }
        });
    }

    function populateFromWidget(widget) {
        resetForm();
        blockIdInput.value = widget.dataset.id || '';
        deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

        const existing = widget.dataset.images ? JSON.parse(widget.dataset.images) : []; // ожидаем блок.images = [{url, is_cover},...]
        existing.forEach((it, idx) => {
            images.push({
                tempId: `existing-${idx}-${Math.random().toString(36).slice(2,8)}`,
                id: it.id || null,
                url: it.url,
                isNew: false,
                isCover: Boolean(it.is_cover)
            });
        });

        // если нет отмеченного cover — первое
        if (!images.some(i => i.isCover) && images.length) images[0].isCover = true;

        renderPreviews();
        openModal(modal);
    }

    // открыть модалку при клике на виджет gallery
    container.addEventListener('click', (e) => {
        const widget = e.target.closest('.widget[data-type="gallery"]');
        if (!widget) return;

        const opened = document.querySelector(".modal-wrapper.active");
        if (opened) closeModal(opened);

        if (widget.dataset.id) {
            populateFromWidget(widget);
        } else {
            resetForm();
            openModal(modal);
        }
    });

    registerModalCloseHandlers(modal, resetForm, controller);

    addFilesBtn.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', () => {
        const files = Array.from(fileInput.files || []);
        files.forEach(f => {
            const reader = new FileReader();
            const tempId = `new-${Math.random().toString(36).slice(2,8)}`;
            reader.onload = (ev) => {
                images.push({
                    tempId,
                    file: f,
                    url: ev.target.result,
                    isNew: true,
                    isCover: images.length === 0 // первый добавленный — по умолчанию cover если нет других
                });
                renderPreviews();
            };
            reader.readAsDataURL(f);
        });

        // очистим input чтобы можно было добавить те же файлы снова
        fileInput.value = '';
    });

    // сабмит — отправляем новые файлы и порядок/мета существующих
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (isSaving) return;
        if (images.length === 0) {
            showNotification('Добавьте хотя бы одно изображение');
            return;
        }

        isSaving = true;
        saveBtn.disabled = true;
        saveBtn.classList.add('disabled');

        const fd = new FormData();
        const blockId = blockIdInput.value;
        if (blockId) fd.append('block_id', blockId);

        // Соберём metadata: существующие и новые в порядке текущем
        const existing_meta = [];
        images.forEach((it, idx) => {
            if (it.isNew && it.file) {
                fd.append('images', it.file); // сервер примет как список файлов под key 'images'
            } else {
                existing_meta.push({
                    id: it.id || null,
                    url: it.url,
                    is_cover: !!it.isCover
                });
            }
        });

        fd.append('existing_images', JSON.stringify(existing_meta));
        fd.append('order', JSON.stringify(images.map(it => it.id || null)));
        fd.append('cover_index', String(images.findIndex(i => i.isCover)));

        try {
            const block = await saveGallery(modal, fd, controller.signal);
            // обновляем/создаём элемент widget в DOM (аналог images.js)
            let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
            const template = container.querySelector('.widget.template[data-type="image"]') || container.querySelector('.widget.template[data-type="gallery"]');
            if (!widgetEl) {
                widgetEl = (template ? template.cloneNode(true) : document.createElement('div'));
                widgetEl.classList.remove('template');
                widgetEl.style.display = '';
                widgetEl.classList.add('gallery-preview');
                const divider = container.querySelector('.content-divider');
                container.insertBefore(widgetEl, divider);
            }

            widgetEl.dataset.id = block.id;
            widgetEl.dataset.type = 'gallery';
            widgetEl.dataset.images = JSON.stringify(block.images || []);
            // render visual (use first image as background)
            const first = (block.images && block.images.length) ? block.images[0].url : '';
            widgetEl.style.setProperty('--bg-image', `url(${first})`);
            widgetEl.style.backgroundImage = `url(${first})`;
            widgetEl.style.backgroundPosition = 'center center';
            closeModal(modal);
            resetForm();
        } catch (err) {
            console.error('Ошибка сохранения галереи', err);
        } finally {
            isSaving = false;
            saveBtn.disabled = false;
            saveBtn.classList.remove('disabled');
        }
    });

    // удалить весь блок (вызов существующего delete_block)
    deleteBtn.addEventListener('click', async () => {
        const blockId = blockIdInput.value;
        if (!blockId) return;
        try {
            await fetch(`/mixlink/delete_block`, {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id: blockId })
            });
            const el = document.querySelector(`.widget[data-id="${blockId}"]`);
            if (el) el.remove();
            closeModal(modal);
            resetForm();
        } catch (err) {
            console.error(err);
            showNotification('Ошибка при удалении блока');
        }
    });

    resetForm();
});
