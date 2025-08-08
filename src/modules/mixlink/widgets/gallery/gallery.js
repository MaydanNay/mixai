// widgets/gallery/gallery.js (исправленная версия)
import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveGallery } from '/mixlink/widgets/block/siteManager.js';
import Sortable from 'https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/modular/sortable.esm.js';

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('.widget-container');
    const modal = document.getElementById('modal-gallery');
    if (!modal) return;

    const form = document.getElementById('gallery-form');
    const fileInput = document.getElementById('gallery-files-input');
    const addFilesBtn = document.getElementById('gallery-add-files');
    const previews = document.getElementById('gallery-previews');
    const blockIdInput = document.getElementById('gallery-block-id');
    const saveBtn = document.getElementById('save-gallery-button');
    const deleteBtn = document.getElementById('delete-gallery-button');
    const progressWrap = document.getElementById('gallery-progress');
    const progressBar = document.getElementById('gallery-progress-bar');
    const progressText = document.getElementById('gallery-progress-text');

    let controller = new AbortController();
    let isSaving = false;

    // state: array of { tempId, id?, url, file?, isNew, isCover, caption, alt }
    let images = [];

    // single Sortable instance (created when needed)
    let sortableInstance = null;

    function uid(prefix='id') { return `${prefix}_${Math.random().toString(36).slice(2,9)}`; }

    // Создаёт интерфейс превью внутри widgetEl и наполняет слайдами images (массив объектов)
    function buildGalleryPreview(widgetEl, images = []) {
        // сохраним drag handle, если он есть (чтобы пользователь мог перетаскивать блок)
        const dragHandle = widgetEl.querySelector('.drag-handle');
        // очистим тело виджета (оставим dragHandle)
        widgetEl.innerHTML = '';
        if (dragHandle) widgetEl.appendChild(dragHandle);

        // root-структура
        const inner = document.createElement('div');
        inner.className = 'gallery-inner';

        const track = document.createElement('div');
        track.className = 'gallery-track';
        inner.appendChild(track);
        widgetEl.appendChild(inner);

        // стрелки
        const left = document.createElement('button');
        left.className = 'gallery-arrow left';
        left.type = 'button';
        left.innerHTML = '◀';
        widgetEl.appendChild(left);

        const right = document.createElement('button');
        right.className = 'gallery-arrow right';
        right.type = 'button';
        right.innerHTML = '▶';
        widgetEl.appendChild(right);

        // dots
        const dotsWrap = document.createElement('div');
        dotsWrap.className = 'gallery-dots';
        widgetEl.appendChild(dotsWrap);

        // наполняем слайдами
        images.forEach((it, idx) => {
            const slide = document.createElement('div');
            slide.className = 'gallery-slide';
            // поддержка разных полей от сервера
            const url = it.thumb_url || it.url || it.image || it.path || '';
            if (url) slide.style.backgroundImage = `url(${url})`;
            // добавим data-index
            slide.dataset.index = String(idx);
            track.appendChild(slide);

            // dot
            const dot = document.createElement('button');
            dot.className = 'gallery-dot';
            dot.type = 'button';
            dot.dataset.index = String(idx);
            dotsWrap.appendChild(dot);

            // клик на dot — промотать к слайду
            dot.addEventListener('click', () => {
                const slideWidth = slide.getBoundingClientRect().width + 14; // gap
                track.scrollTo({ left: slide.offsetLeft - (track.clientWidth - slide.clientWidth) / 2, behavior: 'smooth' });
            });
        });

        // выставим классы
        if (images.length === 0) widgetEl.classList.remove('has-images'); else widgetEl.classList.add('has-images');

        // helper: обновляем active dot при скролле
        let ticking = false;
        function updateActive() {
            if (!track.firstElementChild) return;
            const children = Array.from(track.children);
            // выбрать ближайший к центру видимой области
            const center = track.scrollLeft + track.clientWidth / 2;
            let best = 0, bestDiff = Infinity;
            children.forEach((ch, i) => {
                const rectLeft = ch.offsetLeft;
                const rectCenter = rectLeft + ch.clientWidth / 2;
                const diff = Math.abs(rectCenter - center);
                if (diff < bestDiff) { bestDiff = diff; best = i; }
            });
            // активируем dot
            dotsWrap.querySelectorAll('.gallery-dot').forEach((d, i) => d.classList.toggle('active', i === best));
        }

        track.addEventListener('scroll', () => {
            if (!ticking) {
                window.requestAnimationFrame(() => { updateActive(); ticking = false; });
                ticking = true;
            }
        });

        // стрелки скроллят на ширину одного слайда (приближённо)
        function scrollByDir(dir = 1) {
            const first = track.querySelector('.gallery-slide');
            if (!first) return;
            const step = Math.round(first.getBoundingClientRect().width + 14);
            track.scrollBy({ left: dir * step, behavior: 'smooth' });
        }
        left.addEventListener('click', () => scrollByDir(-1));
        right.addEventListener('click', () => scrollByDir(1));

        // изначально активируем
        setTimeout(() => updateActive(), 120);
    }


    function resetForm() {
        // abort any inflight work for previous modal
        try { controller.abort(); } catch (e) {}
        controller = new AbortController();

        images = [];
        previews.innerHTML = '';
        blockIdInput.value = '';
        deleteBtn.style.display = 'none';
        progressWrap.style.display = 'none';
        progressBar.value = 0;
        progressText.textContent = '';
        isSaving = false;
        if (sortableInstance) {
            // destroy sortable to avoid duplicates (Sortable.destroy exists)
            try { sortableInstance.destroy(); } catch (e) {}
            sortableInstance = null;
        }
    }

    function ensureSortable() {
        if (sortableInstance) return;
        sortableInstance = Sortable.create(previews, {
            animation: 200,
            handle: '.drag-handle',
            onEnd: () => {
                const order = Array.from(previews.children).map(c => c.dataset.tempId);
                images = order.map(id => images.find(i => i.tempId === id));
            }
        });
    }

    function makePreviewCard(item) {
        const card = document.createElement('div');
        card.className = 'gallery-item';
        card.dataset.tempId = item.tempId;
        if (item.isCover) card.classList.add('is-cover');

        const thumb = document.createElement('div'); thumb.className = 'thumb';
        const img = document.createElement('img'); img.alt = item.alt || '';
        img.src = item.url;
        thumb.appendChild(img);
        card.appendChild(thumb);

        const drag = document.createElement('div'); drag.className = 'drag-handle'; drag.textContent = '⋮⋮';
        card.appendChild(drag);

        const actions = document.createElement('div'); actions.className = 'item-actions';
        const star = document.createElement('button'); star.type='button'; star.title='Сделать основным'; star.innerHTML = item.isCover ? '★' : '☆';
        const remove = document.createElement('button'); remove.type='button'; remove.title='Удалить'; remove.innerHTML = '✖';
        actions.appendChild(star); actions.appendChild(remove);
        card.appendChild(actions);

        const meta = document.createElement('div'); meta.className = 'meta';
        const caption = document.createElement('input'); caption.type='text'; caption.placeholder='Подпись (caption)'; caption.value = item.caption || '';
        const alt = document.createElement('input'); alt.type='text'; alt.placeholder='Alt (для SEO)'; alt.value = item.alt || '';
        meta.appendChild(caption); meta.appendChild(alt);
        card.appendChild(meta);

        if (item.isNew) {
            const nb = document.createElement('div'); nb.className = 'new-badge'; nb.textContent = 'Новый';
            card.appendChild(nb);
        }

        // handlers
        star.addEventListener('click', () => {
            images.forEach(i => i.isCover = (i.tempId === item.tempId));
            renderPreviews();
        });
        remove.addEventListener('click', () => {
            images = images.filter(i => i.tempId !== item.tempId);
            renderPreviews();
        });
        caption.addEventListener('input', (e) => { const it = images.find(x=>x.tempId===item.tempId); if (it) it.caption = e.target.value; });
        alt.addEventListener('input', (e) => { const it = images.find(x=>x.tempId===item.tempId); if (it) it.alt = e.target.value; });

        return card;
    }

    function renderPreviews() {
        previews.innerHTML = '';
        images.forEach(item => previews.appendChild(makePreviewCard(item)));
        ensureSortable();
    }

    function populateFromWidget(widget) {
        resetForm();
        blockIdInput.value = widget.dataset.id || '';
        deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

        // safe parse
        let existing = [];
        if (widget.dataset.images) {
            try { existing = JSON.parse(widget.dataset.images); } catch (e) { existing = []; console.warn("gallery: invalid dataset.images JSON", e); }
        }

        existing.forEach((it, idx) => {
            images.push({
                tempId: uid('existing'),
                id: it.id || null,
                url: it.thumb_url || it.url,
                orig_url: it.url,
                isNew: false,
                isCover: !!it.is_cover,
                caption: it.caption || '',
                alt: it.alt || ''
            });
        });

        if (!images.some(i=>i.isCover) && images.length) images[0].isCover = true;
        renderPreviews();
        openModal(modal);
    }

    // click on widget
    container.addEventListener('click', (e) => {
        const widget = e.target.closest('.widget[data-type="gallery"]');
        if (!widget) return;
        const opened = document.querySelector(".modal-wrapper.active");
        if (opened) closeModal(opened);

        if (widget.dataset.id) populateFromWidget(widget);
        else { resetForm(); openModal(modal); }
    });

    registerModalCloseHandlers(modal, resetForm, controller);

    // ensure current controller is aborted when modal is closed by user actions
    modal.querySelectorAll(".close-modal-button").forEach(btn =>
        btn.addEventListener("click", () => {
            try { controller.abort(); } catch (e) {}
        })
    );

    modal.addEventListener("click", (e) => {
        if (e.target === modal) {
            try { controller.abort(); } catch (e) {}
        }
    });

    addFilesBtn.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', () => {
        const files = Array.from(fileInput.files || []);
        files.forEach(f => {
            const reader = new FileReader();
            const tempId = uid('new');
            reader.onload = (ev) => {
                images.push({
                    tempId,
                    file: f,
                    url: ev.target.result,
                    isNew: true,
                    isCover: images.length === 0, // первый новый — cover по умолчанию если пусто
                    caption: '',
                    alt: ''
                });
                renderPreviews();
            };
            reader.readAsDataURL(f);
        });
        // очистим input чтобы можно было добавить те же файлы снова
        fileInput.value = '';
    });

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (isSaving) return;
        if (images.length === 0) { showNotification('Добавьте хотя бы одно изображение'); return; }

        isSaving = true;
        saveBtn.disabled = true; saveBtn.classList.add('disabled');

        // prepare payload
        const fd = new FormData();
        const blockId = blockIdInput.value;
        if (blockId) fd.append('block_id', blockId);

        // kept existing meta (in current order)
        const existing_meta = images.filter(i => !i.isNew).map(i => ({
            id: i.id,
            url: i.orig_url || i.url,
            is_cover: !!i.isCover,
            caption: i.caption || '',
            alt: i.alt || ''
        }));
        fd.append('existing_images', JSON.stringify(existing_meta));

        // new images: append files in order and collect meta aligned
        const new_meta = [];
        images.filter(i => i.isNew).forEach(i => {
            fd.append('images', i.file);
            new_meta.push({ filename: i.file.name, is_cover: !!i.isCover, caption: i.caption || '', alt: i.alt || '' });
        });
        fd.append('new_images_meta', JSON.stringify(new_meta));

        // final order: send ids/placeholder-null for new ones (server will reorder)
        fd.append('order', JSON.stringify(images.map(i => i.id || null)));
        fd.append('cover_index', String(images.findIndex(i => i.isCover)));

        // show progress UI
        progressWrap.style.display = 'block';
        progressBar.value = 0;
        progressText.textContent = 'Подготовка...';

        try {
            // передаём controller.signal в saveGallery
            const block = await saveGallery(modal, fd, controller.signal, (uploaded, total) => {
                const pct = total ? Math.round(uploaded / total * 100) : 0;
                progressBar.value = pct;
                progressText.textContent = `Загружено ${pct}%`;
            });

            // update/insert widget in DOM (robust)
            let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
            // prefer explicit gallery template, fallback to image template
            const template = container.querySelector('.widget.template[data-type="gallery"]') 
                              || container.querySelector('.widget.template[data-type="image"]');

            if (!widgetEl) {
                // clone and prepare
                widgetEl = template ? template.cloneNode(true) : document.createElement('div');
                widgetEl.classList.remove('template');
                // make it visible
                widgetEl.style.display = '';
                // remove known placeholder(s) that live inside template
                const tplPlaceholder = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
                if (tplPlaceholder) tplPlaceholder.remove();

                // Ensure it has a sensible size class (use block.size if provided)
                if (block && block.size) {
                    widgetEl.classList.remove('small','large');
                    widgetEl.classList.add(block.size === 'large' ? 'large' : 'small');
                } else {
                    // default
                    if (!widgetEl.classList.contains('small') && !widgetEl.classList.contains('large')) {
                        widgetEl.classList.add('small');
                    }
                }

                // insert near divider or at the end as fallback
                const divider = container.querySelector('.content-divider');
                if (divider) container.insertBefore(widgetEl, divider);
                else container.appendChild(widgetEl);
            } else {
                // existing widget: make sure to remove old placeholder img if any
                const oldPlace = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
                if (oldPlace) oldPlace.remove();
            }

            // Update dataset and attributes
            widgetEl.dataset.id = block.id;
            widgetEl.dataset.type = 'gallery';
            widgetEl.dataset.images = JSON.stringify(block.images || []);

            // формируем горизонтальную превью-галерею внутри виджета
            buildGalleryPreview(widgetEl, block.images || []);
            closeModal(modal);
            resetForm();
        } catch (err) {
            console.error(err);
            showNotification('Ошибка при сохранении галереи');
        } finally {
            isSaving = false;
            saveBtn.disabled = false; saveBtn.classList.remove('disabled');
            progressWrap.style.display = 'none';
        }
    });

    deleteBtn.addEventListener('click', async () => {
        const blockId = blockIdInput.value;
        if (!blockId) return;
        if (!confirm('Удалить этот блок галереи?')) return;
        try {
            const res = await fetch(`/mixlink/delete_block`, {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id: blockId })
            });
            if (!res.ok) throw new Error('delete failed');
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
    
    // при загрузке: визуализировать все существующие виджеты-галереи
    document.querySelectorAll('.widget[data-type="gallery"]').forEach(w => {
        try {
            const raw = w.dataset.images || '[]';
            const arr = JSON.parse(raw);
            buildGalleryPreview(w, Array.isArray(arr) ? arr : []);
        } catch (e) {
            console.warn('gallery: cannot parse dataset.images', e);
        }
    });
});
