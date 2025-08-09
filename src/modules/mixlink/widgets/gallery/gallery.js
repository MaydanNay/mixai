// // widgets/gallery/gallery.js (исправленная версия)
// import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
// import { saveGallery } from '/mixlink/widgets/block/siteManager.js';
// import Sortable from 'https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/modular/sortable.esm.js';

// document.addEventListener('DOMContentLoaded', () => {
//     const container = document.querySelector('.widget-container');
//     const modal = document.getElementById('modal-gallery');
//     if (!modal) return;

//     const form = document.getElementById('gallery-form');
//     const fileInput = document.getElementById('gallery-files-input');
//     const addFilesBtn = document.getElementById('gallery-add-files');
//     const previews = document.getElementById('gallery-previews');
//     const blockIdInput = document.getElementById('gallery-block-id');
//     const saveBtn = document.getElementById('save-gallery-button');
//     const deleteBtn = document.getElementById('delete-gallery-button');
//     const progressWrap = document.getElementById('gallery-progress');
//     const progressBar = document.getElementById('gallery-progress-bar');
//     const progressText = document.getElementById('gallery-progress-text');
//     const widgetPreview = document.getElementById('gallery-widget-preview');

//     let images = [];
//     let isSaving = false;
//     let sortableInstance = null;
//     let controller = new AbortController();

//     function uid(prefix='id') { return `${prefix}_${Math.random().toString(36).slice(2,9)}`; }

//     // Создаёт интерфейс превью внутри widgetEl и наполняет слайдами images (массив объектов)
//     function buildGalleryPreview(widgetEl, images = []) {
//         const dragHandle = widgetEl.querySelector('.drag-handle');
//         widgetEl.innerHTML = '';
//         if (dragHandle) widgetEl.appendChild(dragHandle);

//         // root-структура
//         const inner = document.createElement('div');
//         inner.className = 'gallery-inner';
//         const track = document.createElement('div');
//         track.className = 'gallery-track';
//         inner.appendChild(track);
//         widgetEl.appendChild(inner);

//         // dots
//         const dotsWrap = document.createElement('div');
//         dotsWrap.className = 'gallery-dots';
//         widgetEl.appendChild(dotsWrap);

//         // наполняем слайдами
//         images.forEach((it, idx) => {
//             const slide = document.createElement('div');
//             slide.className = 'gallery-slide';
//             const url = it.thumb_url || it.url || it.image || it.path || '';
//             if (url) {
//                 const img = document.createElement('img');
//                 img.src = url;
//                 img.alt = it.caption || it.alt || `image-${idx}`;
//                 img.loading = 'lazy';
//                 img.style.height = '100%';
//                 img.style.width = 'auto';
//                 img.style.objectFit = 'contain';
//                 slide.appendChild(img);
//             }
//             slide.dataset.index = String(idx);
//             track.appendChild(slide);

//             // dot
//             const dot = document.createElement('button');
//             dot.className = 'gallery-dot';
//             dot.type = 'button';
//             dot.dataset.index = String(idx);
//             dotsWrap.appendChild(dot);

//             // клик на dot — промотать к слайду
//             dot.addEventListener('click', () => {
//                 track.scrollTo({ left: slide.offsetLeft - (track.clientWidth - slide.clientWidth) / 2, behavior: 'smooth' });
//             });
//         });

//         // выставим классы
//         if (images.length === 0) widgetEl.classList.remove('has-images'); else widgetEl.classList.add('has-images');

//         // helper: обновляем active dot при скролле
//         let ticking = false;
//         function updateActive() {
//             if (!track.firstElementChild) return;
//             const children = Array.from(track.children);
//             // выбрать ближайший к центру видимой области
//             const center = track.scrollLeft + track.clientWidth / 2;
//             let best = 0, bestDiff = Infinity;
//             children.forEach((ch, i) => {
//                 const rectLeft = ch.offsetLeft;
//                 const rectCenter = rectLeft + ch.clientWidth / 2;
//                 const diff = Math.abs(rectCenter - center);
//                 if (diff < bestDiff) { bestDiff = diff; best = i; }
//             });
//             // активируем dot
//             dotsWrap.querySelectorAll('.gallery-dot').forEach((d, i) => d.classList.toggle('active', i === best));
//         }

//         track.addEventListener('scroll', () => {
//             if (!ticking) {
//                 window.requestAnimationFrame(() => { updateActive(); ticking = false; });
//                 ticking = true;
//             }
//         });

//         // стрелки скроллят на ширину одного слайда (приближённо)
//         function scrollByDir(dir = 1) {
//             const first = track.querySelector('.gallery-slide');
//             if (!first) return;
//             const step = Math.round(first.getBoundingClientRect().width + 14);
//             track.scrollBy({ left: dir * step, behavior: 'smooth' });
//         }
//         // изначально активируем
//         setTimeout(() => updateActive(), 120);
//     }


//     function resetForm() {
//         try { controller.abort(); } catch (e) {}
//         controller = new AbortController();

//         images = [];
//         previews.innerHTML = '';
//         blockIdInput.value = '';
//         deleteBtn.style.display = 'none';
//         progressWrap.style.display = 'none';
//         progressBar.value = 0;
//         progressText.textContent = '';
//         isSaving = false;

//         if (widgetPreview) {
//             widgetPreview.innerHTML = '';
//             widgetPreview.classList.remove('has-images');
//         }

//         if (sortableInstance) {
//             try { sortableInstance.destroy(); } catch (e) {}
//             sortableInstance = null;
//         }
//     }

//     function ensureSortable() {
//         if (sortableInstance) return;
//         sortableInstance = Sortable.create(previews, {
//             animation: 200,
//             handle: '.drag-handle',
//             onEnd: () => {
//                 const order = Array.from(previews.children).map(c => c.dataset.tempId);
//                 images = order.map(id => images.find(i => i.tempId === id));
//             }
//         });
//     }

//     function makePreviewCard(item) {
//         const card = document.createElement('div');
//         card.className = 'gallery-item';
//         card.dataset.tempId = item.tempId;

//         const thumb = document.createElement('div'); thumb.className = 'thumb';
//         const img = document.createElement('img'); 
//         img.alt = item.alt || '';
//         img.src = item.url;
//         img.style.height = '100%';
//         img.style.width = 'auto';
//         img.style.objectFit = 'contain';
//         img.loading = 'lazy';
//         thumb.appendChild(img);
//         card.appendChild(thumb);

//         const drag = document.createElement('div'); drag.className = 'drag-handle'; drag.textContent = '⋮⋮';
//         card.appendChild(drag);

//         const actions = document.createElement('div'); 
//         actions.className = 'item-actions';
//         const remove = document.createElement('button'); 
//         remove.type='button'; 
//         remove.title='Удалить'; 
//         remove.innerHTML = '✖';
//         actions.appendChild(remove);
//         card.appendChild(actions);

//         const meta = document.createElement('div'); meta.className = 'meta';
//         const caption = document.createElement('input'); caption.type='text'; caption.placeholder='Подпись (caption)'; caption.value = item.caption || '';
//         meta.appendChild(caption);
//         card.appendChild(meta);

//         if (item.isNew) {
//             const nb = document.createElement('div'); nb.className = 'new-badge'; nb.textContent = 'Новый';
//             card.appendChild(nb);
//         }

//         remove.addEventListener('click', () => {
//             images = images.filter(i => i.tempId !== item.tempId);
//             renderPreviews();
//         });
//         caption.addEventListener('input', (e) => { const it = images.find(x=>x.tempId===item.tempId); if (it) it.caption = e.target.value; });

//         return card;
//     }

//     function renderPreviews() {
//         previews.innerHTML = '';
//         images.forEach(item => previews.appendChild(makePreviewCard(item)));
//         ensureSortable();

//         if (widgetPreview) {
//             if (images.length === 0) {
//                 widgetPreview.innerHTML = '';
//                 widgetPreview.classList.remove('has-images');
//             } else {
//                 buildGalleryPreview(widgetPreview, images);
//             }
//         }
//     }

//     function populateFromWidget(widget) {
//         resetForm();
//         blockIdInput.value = widget.dataset.id || '';
//         deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

//         // safe parse
//         let existing = [];
//         if (widget.dataset.images) {
//             try { existing = JSON.parse(widget.dataset.images); } catch (e) { existing = []; console.warn("gallery: invalid dataset.images JSON", e); }
//         }

//         existing.forEach((it, idx) => {
//             images.push({
//                 tempId: uid('existing'),
//                 id: it.id || null,
//                 url: it.thumb_url || it.url,
//                 orig_url: it.url,
//                 isNew: false,
//                 isCover: false,
//                 caption: it.caption || '',
//                 alt: it.alt || ''
//             });
//         });

//         if (!images.some(i=>i.isCover) && images.length) images[0].isCover = true;
//         renderPreviews();
//         openModal(modal);
//     }

//     // click on widget
//     container.addEventListener('click', (e) => {
//         const widget = e.target.closest('.widget[data-type="gallery"]');
//         if (!widget) return;
//         const opened = document.querySelector(".modal-wrapper.active");
//         if (opened) closeModal(opened);

//         if (widget.dataset.id) populateFromWidget(widget);
//         else { resetForm(); openModal(modal); }
//     });

//     registerModalCloseHandlers(modal, resetForm, controller);

//     // ensure current controller is aborted when modal is closed by user actions
//     modal.querySelectorAll(".close-modal-button").forEach(btn =>
//         btn.addEventListener("click", () => {
//             try { controller.abort(); } catch (e) {}
//         })
//     );

//     modal.addEventListener("click", (e) => {
//         if (e.target === modal) {
//             try { controller.abort(); } catch (e) {}
//         }
//     });

//     addFilesBtn.addEventListener('click', () => fileInput.click());
//     fileInput.addEventListener('change', () => {
//         const files = Array.from(fileInput.files || []);
//         files.forEach(f => {
//             const reader = new FileReader();
//             const tempId = uid('new');
//             reader.onload = (ev) => {
//                 images.push({
//                     tempId,
//                     file: f,
//                     url: ev.target.result,
//                     isNew: true,
//                     isCover: images.length === 0, // первый новый — cover по умолчанию если пусто
//                     caption: '',
//                     alt: ''
//                 });
//                 renderPreviews();
//             };
//             reader.readAsDataURL(f);
//         });
//         // очистим input чтобы можно было добавить те же файлы снова
//         fileInput.value = '';
//     });

//     form.addEventListener('submit', async (e) => {
//         e.preventDefault();
//         if (isSaving) return;
//         if (images.length === 0) { showNotification('Добавьте хотя бы одно изображение'); return; }

//         isSaving = true;
//         saveBtn.disabled = true; saveBtn.classList.add('disabled');

//         // prepare payload
//         const fd = new FormData();
//         const blockId = blockIdInput.value;
//         if (blockId) fd.append('block_id', blockId);

//         // kept existing meta (in current order)
//         const existing_meta = images.filter(i => !i.isNew).map(i => ({
//             id: i.id,
//             url: i.orig_url || i.url,
//             is_cover: !!i.isCover,
//             caption: i.caption || '',
//             alt: i.alt || ''
//         }));
//         fd.append('existing_images', JSON.stringify(existing_meta));

//         // new images: append files in order and collect meta aligned
//         const new_meta = [];
//         images.filter(i => i.isNew).forEach(i => {
//             fd.append('images', i.file);
//             new_meta.push({ filename: i.file.name, is_cover: !!i.isCover, caption: i.caption || '', alt: i.alt || '' });
//         });
//         fd.append('new_images_meta', JSON.stringify(new_meta));
//         fd.append('order', JSON.stringify(images.map(i => i.id || null)));
//         fd.append('cover_index', '0');


//         // show progress UI
//         progressWrap.style.display = 'block';
//         progressBar.value = 0;
//         progressText.textContent = 'Подготовка...';

//         try {
//             // передаём controller.signal в saveGallery
//             const block = await saveGallery(modal, fd, controller.signal, (uploaded, total) => {
//                 const pct = total ? Math.round(uploaded / total * 100) : 0;
//                 progressBar.value = pct;
//                 progressText.textContent = `Загружено ${pct}%`;
//             });

//             // update/insert widget in DOM (robust)
//             let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
//             const template = container.querySelector('.widget.template[data-type="gallery"]') || container.querySelector('.widget.template[data-type="image"]');

//             if (!widgetEl) {
//                 widgetEl = template ? template.cloneNode(true) : document.createElement('div');
//                 widgetEl.querySelectorAll('.gallery-arrow, .gallery-dots, .gallery-inner, .gallery-track').forEach(el => el.remove());
//                 widgetEl.classList.remove('template');
//                 widgetEl.style.display = '';
//                 const tplPlaceholder = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
//                 if (tplPlaceholder) tplPlaceholder.remove();

//                 if (block && block.size) {
//                     widgetEl.classList.remove('small','large');
//                     widgetEl.classList.add(block.size === 'large' ? 'large' : 'small');
//                 } else {
//                     if (!widgetEl.classList.contains('small') && !widgetEl.classList.contains('large')) {
//                         widgetEl.classList.add('small');
//                     }
//                 }

//                 const divider = container.querySelector('.content-divider');
//                 if (divider) container.insertBefore(widgetEl, divider);
//                 else container.appendChild(widgetEl);
//             } else {
//                 const oldPlace = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
//                 if (oldPlace) oldPlace.remove();
//             }

//             // Update dataset and attributes
//             widgetEl.dataset.id = block.id;
//             widgetEl.dataset.type = 'gallery';
//             widgetEl.dataset.images = JSON.stringify(block.images || []);

//             // формируем горизонтальную превью-галерею внутри виджета
//             buildGalleryPreview(widgetEl, block.images || []);
//             closeModal(modal);
//             resetForm();
//         } catch (err) {
//             console.error(err);
//             showNotification('Ошибка при сохранении галереи');
//         } finally {
//             isSaving = false;
//             saveBtn.disabled = false; saveBtn.classList.remove('disabled');
//             progressWrap.style.display = 'none';
//         }
//     });

//     deleteBtn.addEventListener('click', async () => {
//         const blockId = blockIdInput.value;
//         if (!blockId) return;
//         if (!confirm('Удалить этот блок галереи?')) return;
//         try {
//             const res = await fetch(`/mixlink/delete_block`, {
//                 method: 'DELETE',
//                 headers: { 'Content-Type': 'application/json' },
//                 body: JSON.stringify({ id: blockId })
//             });
//             if (!res.ok) throw new Error('delete failed');
//             const el = document.querySelector(`.widget[data-id="${blockId}"]`);
//             if (el) el.remove();
//             closeModal(modal);
//             resetForm();
//         } catch (err) {
//             console.error(err);
//             showNotification('Ошибка при удалении блока');
//         }
//     });
//     resetForm();
    
//     // инициализируем только реальные виджеты-галереи (те, которые сохранены и имеют data-id)
//     document.querySelectorAll('.widget[data-type="gallery"][data-id]').forEach(w => {
//         try {
//             const raw = w.dataset.images || '[]';
//             const arr = JSON.parse(raw);
//             buildGalleryPreview(w, Array.isArray(arr) ? arr : []);
//         } catch (e) {
//             console.warn('gallery: cannot parse dataset.images', e);
//         }
//     });

// });






























// widgets/gallery/gallery.js (доработанная версия)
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
    const widgetPreview = document.getElementById('gallery-widget-preview');

    let images = [];
    let isSaving = false;
    let sortableInstance = null;
    let controller = new AbortController();
    let editingExisting = false; // флаг: мы редактируем сохранённый блок (true) или создаём новый (false)

    let metaModal = null;
    let metaEditingTempId = null;

    function uid(prefix='id') { return `${prefix}_${Math.random().toString(36).slice(2,9)}`; }

    // ====== Meta modal (caption + url) ======
    function createMetaModal() {
        if (metaModal) return metaModal;
        const wrap = document.createElement('div');
        wrap.className = 'inline-meta-modal';
        wrap.style.position = 'fixed';
        wrap.style.left = '0';
        wrap.style.top = '0';
        wrap.style.width = '100%';
        wrap.style.height = '100%';
        wrap.style.display = 'none';
        wrap.style.alignItems = 'center';
        wrap.style.justifyContent = 'center';
        wrap.style.zIndex = 2000;
        wrap.innerHTML = `
            <div class="meta-modal-card" role="dialog" aria-modal="true" style="
                background:#fff; padding:14px; border-radius:8px; width:340px; box-shadow:0 6px 30px rgba(0,0,0,0.18);
            ">
                <h3 style="margin:0 0 8px 0; font-size:16px;">Редактировать изображение</h3>
                <label style="font-size:12px;display:block;margin-bottom:6px;">Подпись</label>
                <input id="meta-caption-input" type="text" style="width:100%;padding:8px;margin-bottom:8px;border:1px solid #e6e6e6;border-radius:6px;" />
                <label style="font-size:12px;display:block;margin-bottom:6px;">URL (опционально)</label>
                <input id="meta-url-input" type="text" style="width:100%;padding:8px;margin-bottom:12px;border:1px solid #e6e6e6;border-radius:6px;" />
                <div style="text-align:right;">
                    <button id="meta-cancel" type="button" style="margin-right:8px;padding:8px 10px;border-radius:6px;border:none;background:#eee;">Отмена</button>
                    <button id="meta-save" type="button" style="padding:8px 12px;border-radius:6px;border:none;background:#2f7bed;color:#fff;">Сохранить</button>
                </div>
            </div>
        `;
        document.body.appendChild(wrap);
        metaModal = wrap;

        wrap.querySelector('#meta-cancel').addEventListener('click', () => hideMetaModal());
        wrap.querySelector('#meta-save').addEventListener('click', () => {
            const cap = wrap.querySelector('#meta-caption-input').value || '';
            const url = wrap.querySelector('#meta-url-input').value || '';
            if (!metaEditingTempId) return hideMetaModal();
            const it = images.find(x => x.tempId === metaEditingTempId);
            if (it) {
                it.caption = cap;
                if (url) it.url = url; // если изменили url — заменим превью
            }
            // обновим карточку превью и widgetPreview
            renderPreviews();
            hideMetaModal();
        });

        return metaModal;
    }

    function showMetaModalFor(item) {
        createMetaModal();
        metaEditingTempId = item.tempId;
        metaModal.style.display = 'flex';
        metaModal.querySelector('#meta-caption-input').value = item.caption || '';
        metaModal.querySelector('#meta-url-input').value = item.url || item.orig_url || '';
    }
    function hideMetaModal() {
        if (!metaModal) return;
        metaModal.style.display = 'none';
        metaEditingTempId = null;
    }

    // Создаёт интерфейс превью внутри widgetEl и наполняет слайдами images (массив объектов)
    function buildGalleryPreview(widgetEl, imagesArr = []) {
        const dragHandle = widgetEl.querySelector('.drag-handle');
        widgetEl.innerHTML = '';
        if (dragHandle) widgetEl.appendChild(dragHandle);

        const inner = document.createElement('div');
        inner.className = 'gallery-inner';
        const track = document.createElement('div');
        track.className = 'gallery-track';
        inner.appendChild(track);
        widgetEl.appendChild(inner);

        const dotsWrap = document.createElement('div');
        dotsWrap.className = 'gallery-dots';
        widgetEl.appendChild(dotsWrap);

        imagesArr.forEach((it, idx) => {
            const slide = document.createElement('div');
            slide.className = 'gallery-slide';
            const url = it.thumb_url || it.url || it.image || it.path || '';
            if (url) {
                const img = document.createElement('img');
                img.src = url;
                img.alt = it.caption || it.alt || `image-${idx}`;
                img.loading = 'lazy';
                img.className = 'gallery-slide-img';
                slide.appendChild(img);
            }
            slide.dataset.index = String(idx);
            track.appendChild(slide);

            const dot = document.createElement('button');
            dot.className = 'gallery-dot';
            dot.type = 'button';
            dot.dataset.index = String(idx);
            dotsWrap.appendChild(dot);

            dot.addEventListener('click', () => {
                track.scrollTo({ left: slide.offsetLeft - (track.clientWidth - slide.clientWidth) / 2, behavior: 'smooth' });
            });
        });

        if (imagesArr.length === 0) widgetEl.classList.remove('has-images'); else widgetEl.classList.add('has-images');

        let ticking = false;
        function updateActive() {
            if (!track.firstElementChild) return;
            const children = Array.from(track.children);
            const center = track.scrollLeft + track.clientWidth / 2;
            let best = 0, bestDiff = Infinity;
            children.forEach((ch, i) => {
                const rectLeft = ch.offsetLeft;
                const rectCenter = rectLeft + ch.clientWidth / 2;
                const diff = Math.abs(rectCenter - center);
                if (diff < bestDiff) { bestDiff = diff; best = i; }
            });
            dotsWrap.querySelectorAll('.gallery-dot').forEach((d, i) => d.classList.toggle('active', i === best));
        }

        track.addEventListener('scroll', () => {
            if (!ticking) {
                window.requestAnimationFrame(() => { updateActive(); ticking = false; });
                ticking = true;
            }
        });

        setTimeout(() => updateActive(), 120);
    }


    function resetForm() {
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
        editingExisting = false;

        if (widgetPreview) {
            widgetPreview.innerHTML = '';
            widgetPreview.classList.remove('has-images');
        }

        if (sortableInstance) {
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

        const thumb = document.createElement('div'); thumb.className = 'thumb';
        const img = document.createElement('img');
        img.alt = item.alt || '';
        img.src = item.url;
        img.loading = 'lazy';
        img.className = 'preview-thumb-img';
        thumb.appendChild(img);
        card.appendChild(thumb);

        const drag = document.createElement('div'); drag.className = 'drag-handle'; drag.textContent = '⋮⋮';
        card.appendChild(drag);

        const actions = document.createElement('div');
        actions.className = 'item-actions';
        const remove = document.createElement('button');
        remove.type='button';
        remove.title='Удалить';
        remove.innerHTML = '✖';
        actions.appendChild(remove);

        // edit button рядом с крестиком (эмоджи)
        const edit = document.createElement('button');
        edit.type='button';
        edit.title='Редактировать';
        edit.innerHTML = '✏️';
        actions.appendChild(edit);

        card.appendChild(actions);

        const meta = document.createElement('div'); meta.className = 'meta';
        // Показываем поле подписи ТОЛЬКО если это редактирование существующего блока
        // или если картинка не новая (например, существующая картинка).
        if (editingExisting || !item.isNew) {
            const caption = document.createElement('input');
            caption.type='text';
            caption.placeholder='Подпись (caption)';
            caption.value = item.caption || '';
            caption.addEventListener('input', (e) => { const it = images.find(x=>x.tempId===item.tempId); if (it) it.caption = e.target.value; });
            meta.appendChild(caption);
        }
        card.appendChild(meta);

        if (item.isNew) {
            const nb = document.createElement('div'); nb.className = 'new-badge'; nb.textContent = 'Новый';
            card.appendChild(nb);
        }

        remove.addEventListener('click', () => {
            images = images.filter(i => i.tempId !== item.tempId);
            renderPreviews();
        });

        edit.addEventListener('click', () => {
            showMetaModalFor(item);
        });

        return card;
    }

    function renderPreviews() {
        previews.innerHTML = '';
        images.forEach(item => previews.appendChild(makePreviewCard(item)));
        ensureSortable();

        if (widgetPreview) {
            if (images.length === 0) {
                widgetPreview.innerHTML = '';
                widgetPreview.classList.remove('has-images');
            } else {
                buildGalleryPreview(widgetPreview, images);
            }
        }
    }

    function populateFromWidget(widget) {
        resetForm();
        blockIdInput.value = widget.dataset.id || '';
        editingExisting = !!widget.dataset.id;
        deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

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
                isCover: false,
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
                    isCover: images.length === 0,
                    caption: '',
                    alt: ''
                });
                renderPreviews();
            };
            reader.readAsDataURL(f);
        });
        fileInput.value = '';
    });

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (isSaving) return;
        if (images.length === 0) { showNotification('Добавьте хотя бы одно изображение'); return; }

        isSaving = true;
        saveBtn.disabled = true; saveBtn.classList.add('disabled');

        const fd = new FormData();
        const blockId = blockIdInput.value;
        if (blockId) fd.append('block_id', blockId);

        const existing_meta = images.filter(i => !i.isNew).map(i => ({
            id: i.id,
            url: i.orig_url || i.url,
            is_cover: !!i.isCover,
            caption: i.caption || '',
            alt: i.alt || ''
        }));
        fd.append('existing_images', JSON.stringify(existing_meta));

        const new_meta = [];
        images.filter(i => i.isNew).forEach(i => {
            fd.append('images', i.file);
            new_meta.push({ filename: i.file.name, is_cover: !!i.isCover, caption: i.caption || '', alt: i.alt || '' });
        });
        fd.append('new_images_meta', JSON.stringify(new_meta));
        fd.append('order', JSON.stringify(images.map(i => i.id || null)));
        fd.append('cover_index', '0');

        progressWrap.style.display = 'block';
        progressBar.value = 0;
        progressText.textContent = 'Подготовка...';

        try {
            const block = await saveGallery(modal, fd, controller.signal, (uploaded, total) => {
                const pct = total ? Math.round(uploaded / total * 100) : 0;
                progressBar.value = pct;
                progressText.textContent = `Загружено ${pct}%`;
            });

            let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
            const template = container.querySelector('.widget.template[data-type="gallery"]') || container.querySelector('.widget.template[data-type="image"]');

            if (!widgetEl) {
                widgetEl = template ? template.cloneNode(true) : document.createElement('div');
                widgetEl.querySelectorAll('.gallery-arrow, .gallery-dots, .gallery-inner, .gallery-track').forEach(el => el.remove());
                widgetEl.classList.remove('template');
                widgetEl.style.display = '';
                const tplPlaceholder = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
                if (tplPlaceholder) tplPlaceholder.remove();

                if (block && block.size) {
                    widgetEl.classList.remove('small','large');
                    widgetEl.classList.add(block.size === 'large' ? 'large' : 'small');
                } else {
                    if (!widgetEl.classList.contains('small') && !widgetEl.classList.contains('large')) {
                        widgetEl.classList.add('small');
                    }
                }

                const divider = container.querySelector('.content-divider');
                if (divider) container.insertBefore(widgetEl, divider);
                else container.appendChild(widgetEl);
            } else {
                const oldPlace = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
                if (oldPlace) oldPlace.remove();
            }

            widgetEl.dataset.id = block.id;
            widgetEl.dataset.type = 'gallery';
            widgetEl.dataset.images = JSON.stringify(block.images || []);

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

    document.querySelectorAll('.widget[data-type="gallery"][data-id]').forEach(w => {
        try {
            const raw = w.dataset.images || '[]';
            const arr = JSON.parse(raw);
            buildGalleryPreview(w, Array.isArray(arr) ? arr : []);
        } catch (e) {
            console.warn('gallery: cannot parse dataset.images', e);
        }
    });

});
