import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveGallery } from '/mixlink/widgets/block/siteManager.js';
import Sortable from 'https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/modular/sortable.esm.js';

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('.widget-container');
    const modal = document.getElementById('modal-gallery');
    if (!modal || !container) return;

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
    const titleInput = modal.querySelector('.gallery-title-input-inline');
    const titleWrapper = modal.querySelector('.gallery-title-wrapper');

    let images = [];
    let isSaving = false;
    let sortableInstance = null;
    let controller = new AbortController();
    let editingExisting = false;
    let metaModal = null;
    let metaEditingTempId = null;
    let ignoreModalClick = false;
    const IGNORE_MODAL_CLICK_MS = 300;

    // helper: generate id
    function uid(prefix = 'id') { return `${prefix}_${Math.random().toString(36).slice(2,9)}`; }

    // Создаёт объект-плейсхолдер (default big image)
    function createDefaultPlaceholder() {
        return {
        tempId: uid('default'),
        url: '/mixlink/basic/images/add-image.svg',
        isNew: false,
        isPlaceholder: true,
        isCover: true,
        caption: '',
        alt: ''
        };
    }

    // Обновляет dataset + визуальную подпись внутри виджета на странице
    function updateWidgetTitleElement(widgetEl, title) {
        if (!widgetEl || widgetEl.classList?.contains('template')) return;
        widgetEl.dataset.title = title || '';

        // видимый текст (если нет — создаём)
        let textEl = widgetEl.querySelector('.gallery-title');
        if (!textEl) {
        textEl = document.createElement('div');
        textEl.className = 'gallery-title';
        const inner = widgetEl.querySelector('.gallery-inner');
        if (inner) widgetEl.insertBefore(textEl, inner);
        else widgetEl.prepend(textEl);
        }
        textEl.textContent = title || '';

        // синхронизируем inline-input внутри блока (если он там есть)
        const inlineInput = widgetEl.querySelector('.gallery-title-input-inline');
        if (inlineInput && inlineInput.value !== (title || '')) inlineInput.value = title || '';
    }

    // Привязывает слушатель к inline-inside-widget input (чтобы правка на странице
    // обновляла dataset и — при открытой модалке — синхронизировала её)
    function attachInlineTitleListenersToWidget(widgetEl) {
        if (!widgetEl) return;
        const inline = widgetEl.querySelector('.gallery-title-input-inline');
        if (!inline) return;
        if (inline.__titleListenerAttached) return;
        inline.__titleListenerAttached = true;

        inline.addEventListener('input', (e) => {
        const val = e.target.value || '';
        updateWidgetTitleElement(widgetEl, val);

        // если эта галерея сейчас открыта в модалке — синхронизируем модалку
        const blockId = widgetEl.dataset.id;
        if (blockId && blockIdInput.value === blockId) {
            if (titleInput) titleInput.value = val;
            updateGalleryTitleInPreview();
        }
        });
    }

  // Показывает/скрывает wrapper с инпутом заголовка в модалке и синхронизирует value
  function setTitleWrapperVisible(visible) {
    if (!titleWrapper) return;
    titleWrapper.style.display = visible ? '' : 'none';
    titleWrapper.setAttribute('aria-hidden', visible ? 'false' : 'true');
  }

  // Обновляет заголовок в превью модалки (widgetPreview)
  function updateGalleryTitleInPreview() {
    if (!widgetPreview) return;
    const hasRealImages = images.some(i => !i.isPlaceholder);
    const title = (titleInput?.value || '').trim();

    let el = widgetPreview.querySelector('.gallery-title');
    if (title && hasRealImages) {
      if (!el) {
        el = document.createElement('div');
        el.className = 'gallery-title';
        const inner = widgetPreview.querySelector('.gallery-inner');
        if (inner) widgetPreview.insertBefore(el, inner);
        else widgetPreview.prepend(el);
      }
      el.textContent = title;
      widgetPreview.classList.add('has-title');
    } else {
      if (el) el.remove();
      widgetPreview.classList.remove('has-title');
    }
  }

  if (titleInput) {
    titleInput.addEventListener('input', () => {
      updateGalleryTitleInPreview();

      // также синхронизируем title на странице при редактировании
      const blockId = blockIdInput.value;
      if (blockId) {
        const widgetOnPage = container.querySelector(`.widget[data-id="${blockId}"]`);
        if (widgetOnPage) updateWidgetTitleElement(widgetOnPage, titleInput.value || '');
      }
    });
  }

  // ---------- Meta modal (caption + url) --------------------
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
      <div class="meta-modal-card" role="dialog" aria-modal="true" style="background:#fff; padding:14px; border-radius:8px; width:340px; box-shadow:0 6px 30px rgba(0,0,0,0.18);">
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

    wrap.querySelector('#meta-cancel').addEventListener('click', hideMetaModal);
    wrap.querySelector('#meta-save').addEventListener('click', () => {
      const cap = wrap.querySelector('#meta-caption-input').value || '';
      const url = wrap.querySelector('#meta-url-input').value || '';
      if (!metaEditingTempId) return hideMetaModal();
      const it = images.find(x => x.tempId === metaEditingTempId);
      if (it) {
        it.caption = cap;
        if (url) it.url = url; // сохраняем ссылку (если нужно хранить)
      }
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

  // ---------- Визуализация preview внутри widget (на странице) ----------
  function buildGalleryPreview(widgetEl, imagesArr = []) {
    // Этот код строит превью на странице (виджет public view)
    const dragHandle = widgetEl.querySelector('.drag-handle');
    widgetEl.innerHTML = '';

    const widgetTitle = widgetEl.dataset?.title || '';
    const hasReal = Array.isArray(imagesArr) && imagesArr.some(i => !(i.isPlaceholder));
    const forceShow = widgetEl.dataset.showTitle === '1';

    if (widgetTitle && (hasReal || forceShow)) {
      const t = document.createElement('div');
      t.className = 'gallery-title';
      t.textContent = widgetTitle;
      t.style.fontWeight = '600';
      t.style.fontSize = '16px';
      widgetEl.appendChild(t);
      widgetEl.classList.add('has-title');
    } else {
      widgetEl.classList.remove('has-title');
    }

    const inner = document.createElement('div');
    inner.className = 'gallery-inner';
    const track = document.createElement('div');
    track.className = 'gallery-track';
    inner.appendChild(track);
    widgetEl.appendChild(inner);

    if (dragHandle) inner.appendChild(dragHandle);

    const dotsWrap = document.createElement('div');
    dotsWrap.className = 'gallery-dots';
    inner.appendChild(dotsWrap);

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

    // Простая логика для активации dot по скроллу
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

  // ---------- PREVIEWS (в модалке) ---------------------------------------
  function buildImagePlaceholderInModal(widgetEl, placeholder) {
    widgetEl.innerHTML = '';

    // Заголовок (если есть)
    const title = (titleInput?.value || '');
    if (title) {
      const t = document.createElement('div');
      t.className = 'gallery-title';
      t.textContent = title;
      t.style.marginBottom = '8px';
      t.style.fontWeight = '600';
      t.style.fontSize = '16px';
      widgetEl.appendChild(t);
    }

    const ph = document.createElement('div');
    ph.className = 'image-placeholder large';
    ph.id = 'image-placeholder';
    ph.style.position = 'relative';
    ph.style.display = 'flex';
    ph.style.alignItems = 'center';
    ph.style.justifyContent = 'center';
    ph.style.flexDirection = 'column';
    ph.style.gap = '12px';
    ph.style.cursor = 'pointer';
    ph.setAttribute('role', 'button');
    ph.setAttribute('tabindex', '0');

    const img = document.createElement('img');
    img.id = 'placeholder-img';
    img.src = placeholder.url || '/mixlink/basic/images/add-image.svg';
    img.alt = placeholder.alt || 'Загрузить';
    img.loading = 'lazy';
    img.style.opacity = '0.85';
    ph.appendChild(img);

    const hint = document.createElement('div');
    hint.className = 'placeholder-hint';
    hint.textContent = 'Добавьте несколько фото';
    hint.style.color = '#bdbdbd';
    hint.style.fontSize = '15px';
    hint.style.pointerEvents = 'none';
    ph.appendChild(hint);

    widgetEl.appendChild(ph);

    // клик/enter/space открывает file input
    ph.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (ignoreModalClick) return;
      if (fileInput && typeof fileInput.click === 'function') fileInput.click();
    });
    ph.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        if (fileInput && typeof fileInput.click === 'function') fileInput.click();
      }
    });
  }

  // Создаёт карточку превью для модалки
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

    const actions = document.createElement('div'); actions.className = 'item-actions';
    const remove = document.createElement('button'); remove.type='button'; remove.title='Удалить'; remove.innerHTML='✖';
    actions.appendChild(remove);

    const edit = document.createElement('button'); edit.type='button'; edit.title='Редактировать'; edit.innerHTML='✏️';
    actions.appendChild(edit);

    card.appendChild(actions);

    const meta = document.createElement('div'); meta.className = 'meta';
    // Показываем поле подписи если редактируем существующий блок либо картинка не новая
    if (editingExisting || !item.isNew) {
      const caption = document.createElement('input');
      caption.type='text'; caption.placeholder='Подпись (caption)'; caption.value = item.caption || '';
      caption.addEventListener('input', (e) => { const it = images.find(x=>x.tempId===item.tempId); if (it) it.caption = e.target.value; });
      meta.appendChild(caption);
    }
    card.appendChild(meta);

    if (item.isNew) { const nb = document.createElement('div'); nb.className='new-badge'; nb.textContent='Новый'; card.appendChild(nb); }

    remove.addEventListener('click', () => {
      // если у элемента был object URL — очистим его
      if (item._objectUrl) try { URL.revokeObjectURL(item._objectUrl); } catch (e) {}
      images = images.filter(i => i.tempId !== item.tempId);
      renderPreviews();
    });

    edit.addEventListener('click', () => showMetaModalFor(item));

    return card;
  }

  function ensureSortable() {
    if (sortableInstance) return;
    sortableInstance = Sortable.create(previews, {
      animation: 200,
      handle: '.drag-handle',
      onEnd: () => {
        const order = Array.from(previews.children).map(c => c.dataset.tempId);
        images = order.map(id => images.find(i => i.tempId === id)).filter(Boolean);
      }
    });
  }

  // Полный рендер превью в модалке (cards) + обновление widgetPreview
  function renderPreviews() {
    previews.innerHTML = '';

    // Если единственный элемент — плейсхолдер, показываем большой placeholder
    if (images.length === 1 && images[0].isPlaceholder) {
      if (sortableInstance) { try { sortableInstance.destroy(); } catch (e) {} sortableInstance = null; }
      if (widgetPreview) buildImagePlaceholderInModal(widgetPreview, images[0]);
      previews.style.display = 'none';
      if (addFilesBtn) addFilesBtn.style.display = 'none';
      setTitleWrapperVisible(false);
      return;
    }

    // Обычный режим: показываем карточки превью
    previews.style.display = '';
    if (addFilesBtn) addFilesBtn.style.display = '';

    images.forEach(item => previews.appendChild(makePreviewCard(item)));
    ensureSortable();

    if (widgetPreview) {
      if (images.length === 0) { widgetPreview.innerHTML = ''; widgetPreview.classList.remove('has-images'); }
      else buildGalleryPreview(widgetPreview, images);
    }

    const hasRealImages = images.some(i => !i.isPlaceholder);
    setTitleWrapperVisible(hasRealImages);
    updateGalleryTitleInPreview();
  }

  // ---------- Reset / populate -------------------------------------------
  function resetForm() {
    try { controller.abort(); } catch (e) {}
    controller = new AbortController();

    // clean up object URLs
    images.forEach(it => { if (it._objectUrl) try { URL.revokeObjectURL(it._objectUrl); } catch (e) {} });

    images = [];
    previews.innerHTML = '';
    blockIdInput.value = '';
    deleteBtn.style.display = 'none';
    progressWrap.style.display = 'none';
    progressBar.value = 0;
    progressText.textContent = '';
    isSaving = false;
    editingExisting = false;
    if (addFilesBtn) addFilesBtn.style.display = '';
    if (titleInput) titleInput.value = '';
    setTitleWrapperVisible(false);
    if (widgetPreview) { widgetPreview.innerHTML = ''; widgetPreview.classList.remove('has-images'); }

    if (sortableInstance) { try { sortableInstance.destroy(); } catch (e) {} sortableInstance = null; }
  }

  function populateFromWidget(widget) {
    resetForm();
    blockIdInput.value = widget.dataset.id || '';
    editingExisting = !!widget.dataset.id;
    deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

    // Заголовок
    const currentBlockTitle = widget.dataset.title || '';
    if (titleInput) titleInput.value = currentBlockTitle;

    // парсим существующие картинки
    let existing = [];
    if (widget.dataset.images) {
      try { existing = JSON.parse(widget.dataset.images); } catch (e) { existing = []; console.warn('gallery: invalid dataset.images JSON', e); }
    }

    const hasExistingReal = Array.isArray(existing) && existing.length > 0;
    setTitleWrapperVisible(hasExistingReal);

    existing.forEach((it) => {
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

    if (!images.some(i => i.isCover) && images.length) images[0].isCover = true;
    renderPreviews();
    openModal(modal);
  }

  // ---------- EVENTS -----------------------------------------------
  // Открытие модалки при клике на виджете в контейнере
  container.addEventListener('click', (e) => {
    const widget = e.target.closest('.widget[data-type="gallery"]');
    if (!widget) return;
    e.preventDefault(); e.stopPropagation();

    const opened = document.querySelector('.modal-wrapper.active');
    if (opened) closeModal(opened);

    if (widget.dataset.id) {
      populateFromWidget(widget);
    } else {
      resetForm();
      images.push(createDefaultPlaceholder());
      renderPreviews();

      // Блокируем первый клик по плейсхолдеру (защита от click-through)
      ignoreModalClick = true;
      setTimeout(() => { ignoreModalClick = false; }, IGNORE_MODAL_CLICK_MS);

      openModal(modal);
    }
  });

  // Хендлеры закрытия модалки — используем registerModalCloseHandlers
  // ВАЖНО: ожидается, что registerModalCloseHandlers сделает close/cleanup при закрытии.
  registerModalCloseHandlers(modal, resetForm, controller);

  // Кнопка "Добавить файлы"
  if (addFilesBtn) addFilesBtn.addEventListener('click', () => fileInput.click());

  fileInput.addEventListener('change', () => {
    const files = Array.from(fileInput.files || []);
    if (files.length === 0) return;

    // если единственный элемент - плейсхолдер, убираем его при добавлении реальных файлов
    if (images.length === 1 && images[0].isPlaceholder) images = [];

    files.forEach(f => {
      const tempId = uid('new');
      // используем createObjectURL для превью (лучше памяти чем readAsDataURL)
      const objectUrl = URL.createObjectURL(f);
      images.push({ tempId, file: f, url: objectUrl, _objectUrl: objectUrl, isNew: true, isCover: images.length === 0, caption: '', alt: '' });
      renderPreviews();
    });
    fileInput.value = '';
  });

  // Сохранение (submit формы)
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (isSaving) return;

    const realImages = images.filter(i => !i.isPlaceholder);
    if (realImages.length === 0) { if (typeof showNotification === 'function') showNotification('Добавьте хотя бы одно изображение'); return; }

    isSaving = true;
    saveBtn.disabled = true; saveBtn.classList.add('disabled');

    const chosenSize = 'large';

    // optimistic UI: вставляем временный виджет
    let optimisticWidget = null;
    try {
      const template = container.querySelector('.widget.template[data-type="gallery"]') || container.querySelector('.widget.template[data-type="image"]');
      if (template) {
        optimisticWidget = template.cloneNode(true);

        // базовая настройка клона как реального виджета
        optimisticWidget.classList.remove('template');
        optimisticWidget.style.display = '';
        optimisticWidget.classList.remove('small','large');
        optimisticWidget.classList.add(chosenSize === 'large' ? 'large' : 'small');
        optimisticWidget.dataset.size = chosenSize;
        optimisticWidget.dataset.optimistic = '1';
        optimisticWidget.dataset.temp = '1';

        // вставляем в DOM
        const divider = container.querySelector('.content-divider');
        if (divider) container.insertBefore(optimisticWidget, divider);
        else container.appendChild(optimisticWidget);

        // --- подготовим данные в той же форме, как вернёт сервер ---
        const placeholderArr = images.filter(i => !i.isPlaceholder)
            .map((it, idx) => ({
                id: it.id || null,
                thumb_url: it.url,
                url: it.url,
                caption: it.caption || '',
                alt: it.alt || ''
            }));

        // выставляем dataset, чтобы buildGalleryPreview/стили работали так же как после reload
        optimisticWidget.dataset.images = JSON.stringify(placeholderArr);
        optimisticWidget.dataset.title = titleInput ? (titleInput.value || '') : '';
        optimisticWidget.dataset.showTitle = (optimisticWidget.dataset.title ? '1' : '0');

        // удаляем шаблонные плейсхолдеры из шаблона, если они остались
        const tplPlaceholder = optimisticWidget.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
        if (tplPlaceholder) tplPlaceholder.remove();

        // Привяжем inline слушатель чтобы правка заголовка на странице работала сразу
        attachInlineTitleListenersToWidget(optimisticWidget)
        // И наконец — рендерим превью одинаково с серверным форматом
        try {
            buildGalleryPreview(optimisticWidget, placeholderArr);
        } catch (err) {
            console.warn('optimistic preview build failed', err);
        }
      }
    } catch (err) { 
        console.warn('optimistic widget error', err); 
    }

    // формируем payload
    const fd = new FormData();
    const blockId = blockIdInput.value;
    if (blockId) fd.append('block_id', blockId);
    if (titleInput && titleInput.value) fd.append('title', titleInput.value);
    fd.append('size', chosenSize);

    const existing_meta = images.filter(i => !i.isNew && !i.isPlaceholder).map(i => ({ id: i.id, url: i.orig_url || i.url, is_cover: !!i.isCover, caption: i.caption || '', alt: i.alt || '' }));
    fd.append('existing_images', JSON.stringify(existing_meta));

    const new_meta = [];
    images.filter(i => i.isNew && !i.isPlaceholder).forEach(i => { fd.append('images', i.file); new_meta.push({ filename: i.file.name, is_cover: !!i.isCover, caption: i.caption || '', alt: i.alt || '' }); });
    fd.append('new_images_meta', JSON.stringify(new_meta));
    fd.append('order', JSON.stringify(images.filter(i=>!i.isPlaceholder).map(i => i.id || null)));
    fd.append('cover_index', '0');

    // progress UI
    progressWrap.style.display = 'block';
    progressBar.value = 0;
    progressText.textContent = 'Подготовка...';

    try {
      const block = await saveGallery(modal, fd, controller.signal, (uploaded, total) => {
        const pct = total ? Math.round(uploaded / total * 100) : 0;
        progressBar.value = pct;
        progressText.textContent = `Загружено ${pct}%`;
      });

      // найдём существующий элемент и обновим/создадим его
      let widgetEl = container.querySelector(`.widget[data-id=\"${block.id}\"]`);
      const template = container.querySelector('.widget.template[data-type="gallery"]') || container.querySelector('.widget.template[data-type="image"]');

      if (!widgetEl) {
        if (optimisticWidget && optimisticWidget.parentNode) {
          widgetEl = optimisticWidget;
          delete widgetEl.dataset.optimistic;
          delete widgetEl.dataset.temp;
        } else {
          widgetEl = template ? template.cloneNode(true) : document.createElement('div');
          widgetEl.classList.remove('template');
          widgetEl.style.display = '';
          const tplPlaceholder = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
          if (tplPlaceholder) tplPlaceholder.remove();
          const divider = container.querySelector('.content-divider');
          if (divider) container.insertBefore(widgetEl, divider); else container.appendChild(widgetEl);
        }
      } else {
        if (optimisticWidget && optimisticWidget.parentNode) optimisticWidget.remove();
        const oldPlace = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
        if (oldPlace) oldPlace.remove();
      }

      // update dataset + visual
      widgetEl.dataset.id = block.id;
      widgetEl.dataset.type = 'gallery';
      widgetEl.dataset.images = JSON.stringify(block.images || []);

      const finalSize = (block.size || chosenSize);
      widgetEl.classList.remove('small','large');
      widgetEl.classList.add(finalSize === 'large' ? 'large' : 'small');
      widgetEl.dataset.size = finalSize;

      widgetEl.dataset.title = block.title || (titleInput ? titleInput.value || '' : '');
      updateWidgetTitleElement(widgetEl, widgetEl.dataset.title || '');
      attachInlineTitleListenersToWidget(widgetEl);

      buildGalleryPreview(widgetEl, block.images || []);
      closeModal(modal);
      resetForm();
      optimisticWidget = null;
    } catch (err) {
      console.error(err);
      if (typeof showNotification === 'function') showNotification('Ошибка при сохранении галереи');
      if (optimisticWidget && optimisticWidget.parentNode) optimisticWidget.remove();
    } finally {
      isSaving = false;
      saveBtn.disabled = false; saveBtn.classList.remove('disabled');
      progressWrap.style.display = 'none';
    }
  });

  // Удаление блока
  deleteBtn.addEventListener('click', async () => {
    const blockId = blockIdInput.value;
    if (!blockId) return;
    if (!confirm('Удалить этот блок галереи?')) return;
    try {
      const res = await fetch(`/mixlink/delete_block`, { method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: blockId }) });
      if (!res.ok) throw new Error('delete failed');
      const el = document.querySelector(`.widget[data-id="${blockId}"]`);
      if (el) el.remove();
      closeModal(modal);
      resetForm();
    } catch (err) {
      console.error(err);
      if (typeof showNotification === 'function') showNotification('Ошибка при удалении блока');
    }
  });

  // ---------- INITIALIZATION (единственный проход) -----------------------
  function initExistingWidgets() {
    const widgets = document.querySelectorAll('.widget[data-type="gallery"][data-id]');
    widgets.forEach(w => {
      updateWidgetTitleElement(w, w.dataset.title || '');
      attachInlineTitleListenersToWidget(w);
      try {
        const raw = w.dataset.images || '[]';
        const arr = JSON.parse(raw);
        buildGalleryPreview(w, Array.isArray(arr) ? arr : []);
      } catch (e) { console.warn('gallery: cannot parse dataset.images', e); }
    });
  }

  // Вызовы и начальное состояние
  initExistingWidgets();
  resetForm();
});

































// import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
// import { saveGallery } from '/mixlink/widgets/block/siteManager.js';
// import Sortable from 'https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/modular/sortable.esm.js';

// document.addEventListener('DOMContentLoaded', () => {
//     const container = document.querySelector('.widget-container');
//     const modal = document.getElementById('modal-gallery');
//     if (!modal) return;

//     const modalContentEl = modal.querySelector('.modal-content');
//     if (modalContentEl) {
//         modalContentEl.addEventListener('click', (e) => {
//             e.stopPropagation();
//         });
//         modalContentEl.addEventListener('keydown', (e) => {
//             const tag = (e.target && e.target.tagName || '').toLowerCase();
//             const isEditable = tag === 'input' || tag === 'textarea' || e.target?.isContentEditable;
//             if (isEditable) return;
//             if (e.key === 'Enter' || e.key === ' ') e.stopPropagation();
//         });
//     }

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
//     const titleInput = modal.querySelector('.gallery-title-input-inline');
//     const titleWrapper = modal.querySelector('.gallery-title-wrapper');
//     let currentBlockTitle = '';

//     // helper to show/hide title input area in modal
//     function setTitleWrapperVisible(visible) {
//         if (!titleWrapper) return;
//         titleWrapper.style.display = visible ? '' : 'none';
//         titleWrapper.setAttribute('aria-hidden', visible ? 'false' : 'true');
//         currentBlockTitle = titleInput ? (titleInput.value || '') : currentBlockTitle;
//         updateGalleryTitleInPreview();
//     }

//     // Обновляет текст/атрибуты виджета на странице
//     function updateWidgetTitleElement(widgetEl, title) {
//         if (!widgetEl) return;
//         if (widgetEl.classList && widgetEl.classList.contains('template')) return;
//         widgetEl.dataset.title = title || '';

//         // обновляем текстовую метку (видимую)
//         let textEl = widgetEl.querySelector('.gallery-title');
//         if (!textEl) {
//             textEl = document.createElement('div');
//             textEl.className = 'gallery-title';
//             const inner = widgetEl.querySelector('.gallery-inner');
//             if (inner) widgetEl.insertBefore(textEl, inner);
//             else widgetEl.prepend(textEl);
//         }
//         textEl.textContent = title || '';

//         // синхронизируем inline-input на странице
//         const inlineInput = widgetEl.querySelector('.gallery-title-input-inline');
//         if (inlineInput && inlineInput.value !== (title || '')) inlineInput.value = title || '';
//     }

//     // Привязывает обработчик к inline-инпуту в блоке (на странице)
//     function attachInlineTitleListenersToWidget(widgetEl) {
//         if (!widgetEl) return;
//         const inline = widgetEl.querySelector('.gallery-title-input-inline');
//         if (!inline) return;
//         // только один слушатель
//         if (inline.__titleListenerAttached) return;
//         inline.__titleListenerAttached = true;

//         inline.addEventListener('input', (e) => {
//             const val = e.target.value || '';
//             updateWidgetTitleElement(widgetEl, val);
//             // если у нас открыта модалка для этого блока — синхронизируем модалку и preview
//             const blockId = widgetEl.dataset.id;
//             if (blockId && blockIdInput.value === blockId) {
//                 currentBlockTitle = val;
//                 if (titleInput) titleInput.value = val;
//                 updateGalleryTitleInPreview();
//             }
//         });
//     }


//     let images = [];
//     let isSaving = false;
//     let sortableInstance = null;
//     let controller = new AbortController();
//     let editingExisting = false;
//     let metaModal = null;
//     let metaEditingTempId = null;
//     let ignoreModalClick = false;
//     const IGNORE_MODAL_CLICK_MS = 300;

//     function uid(prefix='id') { return `${prefix}_${Math.random().toString(36).slice(2,9)}`; }

//     function createDefaultPlaceholder() {
//         return {
//             tempId: uid('default'),
//             url: '/mixlink/basic/images/add-image.svg',
//             isNew: false,
//             isPlaceholder: true,
//             isCover: true,
//             caption: '',
//             alt: ''
//         };
//     }

//     // Инициализация для уже отрисованных блоков
//     document.querySelectorAll('.widget[data-type="gallery"][data-id]').forEach(w => {
//         updateWidgetTitleElement(w, w.dataset.title || '');
//         attachInlineTitleListenersToWidget(w);
//     });

//     // ---- helper: обновление заголовка в превью модалки без полной перерисовки
//     function updateGalleryTitleInPreview() {
//         if (!widgetPreview) return;
//         let el = widgetPreview.querySelector('.gallery-title');
//         const hasRealImages = images.some(i => !i.isPlaceholder);
//         const title = (titleInput && typeof titleInput.value === 'string') ? titleInput.value.trim() : currentBlockTitle || '';

//         if (title && hasRealImages) {
//             if (!el) {
//                 el = document.createElement('div');
//                 el.className = 'gallery-title';
//                 const inner = widgetPreview.querySelector('.gallery-inner');
//                 if (inner) widgetPreview.insertBefore(el, inner);
//                 else widgetPreview.prepend(el);
//             }
//             el.textContent = title;
//             widgetPreview.classList.add('has-title');
//         } else {
//             if (el) el.remove();
//             widgetPreview.classList.remove('has-title');
//         }
//     }

//     if (titleInput) {
//         titleInput.addEventListener('input', (e) => {
//             currentBlockTitle = e.target.value || '';
//             updateGalleryTitleInPreview();

//             // если мы редактируем существующий блок — обновим инпут/текст на странице
//             const blockId = blockIdInput.value;
//             if (blockId) {
//                 const widgetOnPage = container.querySelector(`.widget[data-id="${blockId}"]`);
//                 if (widgetOnPage) {
//                     updateWidgetTitleElement(widgetOnPage, currentBlockTitle);
//                 }
//             }
//         });
//     }


//     // Добавляем helper — отрисовка IMAGE-style placeholder в модалке
//     function buildImagePlaceholderInModal(widgetEl, placeholder) {
//         widgetEl.innerHTML = '';

//         // Заголовок
//         const title = (titleInput && typeof titleInput.value === 'string') ? titleInput.value : currentBlockTitle;
//         if (title) {
//             const t = document.createElement('div');
//             t.className = 'gallery-title';
//             t.textContent = title;
//             t.style.marginBottom = '8px';
//             t.style.fontWeight = '600';
//             t.style.fontSize = '16px';
//             widgetEl.appendChild(t);
//         }

//         const ph = document.createElement('div');
//         ph.className = 'image-placeholder large';
//         ph.id = 'image-placeholder';
//         ph.style.position = 'relative';
//         ph.style.display = 'flex';
//         ph.style.alignItems = 'center';
//         ph.style.justifyContent = 'center';
//         ph.style.flexDirection = 'column';
//         ph.style.gap = '12px';
//         ph.style.cursor = 'pointer';
//         ph.setAttribute('role', 'button');
//         ph.setAttribute('tabindex', '0');

//         const img = document.createElement('img');
//         img.id = 'placeholder-img';
//         img.src = placeholder.url || '/mixlink/basic/images/add-image.svg';
//         img.alt = placeholder.alt || 'Загрузить';
//         img.loading = 'lazy';
//         img.style.opacity = '0.85';
//         ph.appendChild(img);

//         const hint = document.createElement('div');
//         hint.className = 'placeholder-hint';
//         hint.textContent = 'Добавьте несколько фото';
//         hint.style.color = '#bdbdbd';
//         hint.style.fontSize = '15px';
//         hint.style.pointerEvents = 'none';
//         ph.appendChild(hint);

//         widgetEl.appendChild(ph);

//         // клик по плейсхолдеру — открываем file input
//         ph.addEventListener('click', (e) => {
//             e.preventDefault();
//             e.stopPropagation();

//             if (ignoreModalClick) return;
//             if (fileInput && typeof fileInput.click === 'function') fileInput.click();
//         });

//         // клавиатурная доступность: Enter / Space — привязка к самому плейсхолдеру
//         ph.addEventListener('keydown', (e) => {
//             e.stopPropagation();

//             if (e.key === 'Enter' || e.key === ' ') {
//                 e.preventDefault();
//                 if (fileInput && typeof fileInput.click === 'function') fileInput.click();
//             }
//         });
//     }

//     // ====== Meta modal (caption + url) ======
//     function createMetaModal() {
//         if (metaModal) return metaModal;
//         const wrap = document.createElement('div');
//         wrap.className = 'inline-meta-modal';
//         wrap.style.position = 'fixed';
//         wrap.style.left = '0';
//         wrap.style.top = '0';
//         wrap.style.width = '100%';
//         wrap.style.height = '100%';
//         wrap.style.display = 'none';
//         wrap.style.alignItems = 'center';
//         wrap.style.justifyContent = 'center';
//         wrap.style.zIndex = 2000;
//         wrap.innerHTML = `
//             <div class="meta-modal-card" role="dialog" aria-modal="true" style="
//                 background:#fff; padding:14px; border-radius:8px; width:340px; box-shadow:0 6px 30px rgba(0,0,0,0.18);
//             ">
//                 <h3 style="margin:0 0 8px 0; font-size:16px;">Редактировать изображение</h3>
//                 <label style="font-size:12px;display:block;margin-bottom:6px;">Подпись</label>
//                 <input id="meta-caption-input" type="text" style="width:100%;padding:8px;margin-bottom:8px;border:1px solid #e6e6e6;border-radius:6px;" />
//                 <label style="font-size:12px;display:block;margin-bottom:6px;">URL (опционально)</label>
//                 <input id="meta-url-input" type="text" style="width:100%;padding:8px;margin-bottom:12px;border:1px solid #e6e6e6;border-radius:6px;" />
//                 <div style="text-align:right;">
//                     <button id="meta-cancel" type="button" style="margin-right:8px;padding:8px 10px;border-radius:6px;border:none;background:#eee;">Отмена</button>
//                     <button id="meta-save" type="button" style="padding:8px 12px;border-radius:6px;border:none;background:#2f7bed;color:#fff;">Сохранить</button>
//                 </div>
//             </div>
//         `;
//         document.body.appendChild(wrap);
//         metaModal = wrap;

//         wrap.querySelector('#meta-cancel').addEventListener('click', () => hideMetaModal());
//         wrap.querySelector('#meta-save').addEventListener('click', () => {
//             const cap = wrap.querySelector('#meta-caption-input').value || '';
//             const url = wrap.querySelector('#meta-url-input').value || '';
//             if (!metaEditingTempId) return hideMetaModal();
//             const it = images.find(x => x.tempId === metaEditingTempId);
//             if (it) {
//                 it.caption = cap;
//                 if (url) it.url = url;
//             }
//             renderPreviews();
//             hideMetaModal();
//         });
//         return metaModal;
//     }

//     function showMetaModalFor(item) {
//         createMetaModal();
//         metaEditingTempId = item.tempId;
//         metaModal.style.display = 'flex';
//         metaModal.querySelector('#meta-caption-input').value = item.caption || '';
//         metaModal.querySelector('#meta-url-input').value = item.url || item.orig_url || '';
//     }

//     function hideMetaModal() {
//         if (!metaModal) return;
//         metaModal.style.display = 'none';
//         metaEditingTempId = null;
//     }

//     // Создаёт интерфейс превью внутри widgetEl и наполняет слайдами images (массив объектов)
//     function buildGalleryPreview(widgetEl, imagesArr = []) {
//         const dragHandle = widgetEl.querySelector('.drag-handle');
//         widgetEl.innerHTML = '';

//         // Заголовок: берем прежде всего из dataset виджета (если есть), иначе из currentBlockTitle (модалка)
//         const widgetTitle = widgetEl.dataset?.title || currentBlockTitle || '';
//         const hasReal = Array.isArray(imagesArr) && imagesArr.some(i => !(i.isPlaceholder));
//         const forceShow = widgetEl.dataset.showTitle === '1';

//         if (widgetTitle && (hasReal || forceShow)) {
//             const t = document.createElement('div');
//             t.className = 'gallery-title';
//             t.textContent = widgetTitle;
//             t.style.fontWeight = '600';
//             t.style.fontSize = '16px';
//             widgetEl.appendChild(t);
//             widgetEl.classList.add('has-title');
//         } else {
//             widgetEl.classList.remove('has-title');
//         }
//         const inner = document.createElement('div');
//         inner.className = 'gallery-inner';
//         const track = document.createElement('div');
//         track.className = 'gallery-track';
//         inner.appendChild(track);
//         widgetEl.appendChild(inner);

//         if (dragHandle) inner.appendChild(dragHandle);

//         // разместим dots ВНУТРИ .gallery-inner чтобы они позиционировались относительно этой области
//         const dotsWrap = document.createElement('div');
//         dotsWrap.className = 'gallery-dots';
//         inner.appendChild(dotsWrap);

//         imagesArr.forEach((it, idx) => {
//             const slide = document.createElement('div');
//             slide.className = 'gallery-slide';
//             const url = it.thumb_url || it.url || it.image || it.path || '';
//             if (url) {
//                 const img = document.createElement('img');
//                 img.src = url;
//                 img.alt = it.caption || it.alt || `image-${idx}`;
//                 img.loading = 'lazy';
//                 img.className = 'gallery-slide-img';
//                 slide.appendChild(img);
//             }
//             slide.dataset.index = String(idx);
//             track.appendChild(slide);

//             const dot = document.createElement('button');
//             dot.className = 'gallery-dot';
//             dot.type = 'button';
//             dot.dataset.index = String(idx);
//             dotsWrap.appendChild(dot);

//             dot.addEventListener('click', () => {
//                 track.scrollTo({ left: slide.offsetLeft - (track.clientWidth - slide.clientWidth) / 2, behavior: 'smooth' });
//             });
//         });

//         if (imagesArr.length === 0) widgetEl.classList.remove('has-images'); else widgetEl.classList.add('has-images');

//         let ticking = false;
//         function updateActive() {
//             if (!track.firstElementChild) return;
//             const children = Array.from(track.children);
//             const center = track.scrollLeft + track.clientWidth / 2;
//             let best = 0, bestDiff = Infinity;
//             children.forEach((ch, i) => {
//                 const rectLeft = ch.offsetLeft;
//                 const rectCenter = rectLeft + ch.clientWidth / 2;
//                 const diff = Math.abs(rectCenter - center);
//                 if (diff < bestDiff) { bestDiff = diff; best = i; }
//             });
//             dotsWrap.querySelectorAll('.gallery-dot').forEach((d, i) => d.classList.toggle('active', i === best));
//         }

//         track.addEventListener('scroll', () => {
//             if (!ticking) {
//                 window.requestAnimationFrame(() => { updateActive(); ticking = false; });
//                 ticking = true;
//             }
//         });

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
//         editingExisting = false;

//         // вернуть видимость кнопки добавления фото (по умолчанию видима)
//         if (addFilesBtn) addFilesBtn.style.display = '';

//         // Заголовок
//         currentBlockTitle = '';
//         if (titleInput) titleInput.value = '';

//         // Скрываем инпут заголовка по умолчанию при создании нового блока
//         setTitleWrapperVisible(false);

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
//         img.loading = 'lazy';
//         img.className = 'preview-thumb-img';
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

//         // edit button рядом с крестиком (эмоджи)
//         const edit = document.createElement('button');
//         edit.type='button';
//         edit.title='Редактировать';
//         edit.innerHTML = '✏️';
//         actions.appendChild(edit);

//         card.appendChild(actions);

//         const meta = document.createElement('div'); meta.className = 'meta';
//         // Показываем поле подписи ТОЛЬКО если это редактирование существующего блока
//         // или если картинка не новая (например, существующая картинка).
//         if (editingExisting || !item.isNew) {
//             const caption = document.createElement('input');
//             caption.type='text';
//             caption.placeholder='Подпись (caption)';
//             caption.value = item.caption || '';
//             caption.addEventListener('input', (e) => { const it = images.find(x=>x.tempId===item.tempId); if (it) it.caption = e.target.value; });
//             meta.appendChild(caption);
//         }
//         card.appendChild(meta);

//         if (item.isNew) {
//             const nb = document.createElement('div'); nb.className = 'new-badge'; nb.textContent = 'Новый';
//             card.appendChild(nb);
//         }

//         remove.addEventListener('click', () => {
//             images = images.filter(i => i.tempId !== item.tempId);
//             renderPreviews();
//         });

//         edit.addEventListener('click', () => {
//             showMetaModalFor(item);
//         });

//         return card;
//     }

//     // обновляем renderPreviews() — если единственный элемент — плейсхолдер, показываем image-placeholder
//     function renderPreviews() {
//         previews.innerHTML = '';

//         // Если единственный элемент — плейсхолдер, не создаём gallery-item, а показываем image-style placeholder
//         if (images.length === 1 && images[0].isPlaceholder) {
//             // не создаём карточки превью
//             if (sortableInstance) {
//                 try { sortableInstance.destroy(); } catch (e) {}
//                 sortableInstance = null;
//             }
//             // строим большой image-placeholder внутри модалки
//             if (widgetPreview) {
//                 buildImagePlaceholderInModal(widgetPreview, images[0]);
//                 widgetPreview.classList.remove('has-images');
//             }
//             // скрываем панель превью и кнопку "Добавить фото"
//             previews.style.display = 'none';
//             addFilesBtn.style.display = 'none';
//             // скрываем инпут заголовка пока нет реальных изображений
//             setTitleWrapperVisible(false);
//             return;
//         }

//         // для обычного режима — показываем превью-карточки и кнопку Добавить фото
//         previews.style.display = '';
//         addFilesBtn.style.display = '';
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

//         // Показываем инпут заголовка в модалке только если есть хотя бы одно реальное изображение
//         const hasRealImages = images.some(i => !i.isPlaceholder);
//         setTitleWrapperVisible(hasRealImages);

//         // и обновляем заголовок в превью (в случае, если инпут виден)
//         updateGalleryTitleInPreview();
//     }

//     function populateFromWidget(widget) {
//         resetForm();
//         blockIdInput.value = widget.dataset.id || '';
//         editingExisting = !!widget.dataset.id;
//         deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

//         // Заголовок
//         currentBlockTitle = widget.dataset.title || '';
//         if (titleInput) titleInput.value = currentBlockTitle;
//         // но покажем инпут только если у виджета есть реальные изображения
//         let existing = [];
//         if (widget.dataset.images) {
//             try { existing = JSON.parse(widget.dataset.images); } catch (e) { existing = []; console.warn("gallery: invalid dataset.images JSON", e); }
//         }

//         // показать/скрыть titleWrapper в зависимости от наличия изображений
//         const hasExistingReal = Array.isArray(existing) && existing.length > 0;
//         setTitleWrapperVisible(hasExistingReal);

//         // также обновим inline input внутри самого виджета на странице (если есть)
//         const inlineOnPage = widget.querySelector('.gallery-title-input-inline');
//         if (inlineOnPage) inlineOnPage.value = currentBlockTitle;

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

//     container.addEventListener('click', (e) => {
//         const widget = e.target.closest('.widget[data-type="gallery"]');
//         if (!widget) return;

//         // остановим дальнейшую обработку исходного клика — это важно
//         e.preventDefault();
//         e.stopPropagation();

//         const opened = document.querySelector(".modal-wrapper.active");
//         if (opened) closeModal(opened);

//         if (widget.dataset.id) {
//             populateFromWidget(widget);
//         } else {
//             resetForm();
//             images.push(createDefaultPlaceholder());
//             renderPreviews();

//             // Блокируем первый клик по плейсхолдеру (защита от "click-through")
//             ignoreModalClick = true;
//             setTimeout(() => { ignoreModalClick = false; }, IGNORE_MODAL_CLICK_MS);

//             openModal(modal);
//         }
//     });

//     registerModalCloseHandlers(modal, resetForm, controller);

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

//         // если единственный элемент - плейсхолдер, убираем его при добавлении реальных файлов
//         if (images.length === 1 && images[0].isPlaceholder) {
//             images = [];
//         }

//         files.forEach(f => {
//             const reader = new FileReader();
//             const tempId = uid('new');
//             reader.onload = (ev) => {
//                 images.push({
//                     tempId,
//                     file: f,
//                     url: ev.target.result,
//                     isNew: true,
//                     isCover: images.length === 0,
//                     caption: '',
//                     alt: ''
//                 });
//                 // после добавления файлов делаем кнопку "Добавить фото" видимой
//                 addFilesBtn.style.display = '';
//                 renderPreviews();
//             };
//             reader.readAsDataURL(f);
//         });
//         fileInput.value = '';
//     });

//     form.addEventListener('submit', async (e) => {
//         e.preventDefault();
//         if (isSaving) return;

//         // считаем только реальные изображения (без плейсхолдеров)
//         const realImages = images.filter(i => !i.isPlaceholder);
//         if (realImages.length === 0) { showNotification('Добавьте хотя бы одно изображение'); return; }

//         isSaving = true;
//         saveBtn.disabled = true; saveBtn.classList.add('disabled');

//         // --- выбираем размер (по умолчанию large) и optimistic UI ---
//         const chosenSize = 'large'; // можно брать из UI если есть выбор
//         // Создаём optimistic widget (вставляем в DOM до ответа сервера)
//         let optimisticWidget = null;
//         try {
//             const template = container.querySelector('.widget.template[data-type="gallery"]') || container.querySelector('.widget.template[data-type="image"]');
//             if (template) {
//                 optimisticWidget = template.cloneNode(true);
//                 // убираем шаблонную метку
//                 optimisticWidget.classList.remove('template');
//                 optimisticWidget.style.display = '';
//                 // применяем optimistic size сразу
//                 optimisticWidget.classList.remove('small','large');
//                 optimisticWidget.classList.add(chosenSize === 'large' ? 'large' : 'small');
//                 optimisticWidget.dataset.size = chosenSize;
//                 optimisticWidget.dataset.optimistic = '1';
//                 // пометим временным id, чтобы не путать с реальными
//                 optimisticWidget.dataset.temp = '1';
//                 // вставим перед divider (или в конец)
//                 const divider = container.querySelector('.content-divider');
//                 if (divider) container.insertBefore(optimisticWidget, divider);
//                 else container.appendChild(optimisticWidget);

//                 // построй превью внутри optimistic (лучше пустой/placeholder)
//                 try {
//                   const placeholderArr = images.filter(i=>!i.isPlaceholder).map((it, idx)=>({
//                     thumb_url: it.url,
//                     url: it.url,
//                     caption: it.caption || ''
//                   }));
//                   buildGalleryPreview(optimisticWidget, placeholderArr);
//                 } catch (err) {
//                   // ignore preview build errors
//                 }
//             }
//         } catch (err) {
//             console.warn('optimistic widget error', err);
//         }

//         // формируем payload
//         const fd = new FormData();
//         const blockId = blockIdInput.value;
//         if (blockId) fd.append('block_id', blockId);
//         if (titleInput && titleInput.value) fd.append('title', titleInput.value);
//         fd.append('size', chosenSize);
        
//         const existing_meta = images.filter(i => !i.isNew && !i.isPlaceholder).map(i => ({
//             id: i.id,
//             url: i.orig_url || i.url,
//             is_cover: !!i.isCover,
//             caption: i.caption || '',
//             alt: i.alt || ''
//         }));
//         fd.append('existing_images', JSON.stringify(existing_meta));

//         const new_meta = [];
//         images.filter(i => i.isNew && !i.isPlaceholder).forEach(i => {
//             fd.append('images', i.file);
//             new_meta.push({ filename: i.file.name, is_cover: !!i.isCover, caption: i.caption || '', alt: i.alt || '' });
//         });
//         fd.append('new_images_meta', JSON.stringify(new_meta));
//         fd.append('order', JSON.stringify(images.filter(i=>!i.isPlaceholder).map(i => i.id || null)));
//         fd.append('cover_index', '0');

//         progressWrap.style.display = 'block';
//         progressBar.value = 0;
//         progressText.textContent = 'Подготовка...';

//         try {
//             const block = await saveGallery(modal, fd, controller.signal, (uploaded, total) => {
//                 const pct = total ? Math.round(uploaded / total * 100) : 0;
//                 progressBar.value = pct;
//                 progressText.textContent = `Загружено ${pct}%`;
//             });

//             let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
//             const template = container.querySelector('.widget.template[data-type="gallery"]') || container.querySelector('.widget.template[data-type="image"]');

//             if (!widgetEl) {
//                 if (optimisticWidget && optimisticWidget.parentNode) {
//                     // используем optimistic widget как реальный
//                     widgetEl = optimisticWidget;
//                     delete widgetEl.dataset.optimistic;
//                     delete widgetEl.dataset.temp;
//                     // убедимся, что класс размера будет синхронизирован ниже
//                 } else {
//                     // клонируем шаблон, если optimistic не был вставлен
//                     widgetEl = template ? template.cloneNode(true) : document.createElement('div');
//                     widgetEl.classList.remove('template');
//                     widgetEl.style.display = '';
//                     const tplPlaceholder = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
//                     if (tplPlaceholder) tplPlaceholder.remove();

//                     const divider = container.querySelector('.content-divider');
//                     if (divider) container.insertBefore(widgetEl, divider);
//                     else container.appendChild(widgetEl);
//                 }
//             } else {
//                 // если есть существующий виджет на странице и у нас есть optimistic — удалим временный, чтобы не дублировалось
//                 if (optimisticWidget && optimisticWidget.parentNode) optimisticWidget.remove();
//                 const oldPlace = widgetEl.querySelector('.gallery-template-placeholder, .gallery-thumb-placeholder, .block-preview-img');
//                 if (oldPlace) oldPlace.remove();
//             }

//             // Обновляем dataset и визуал
//             widgetEl.dataset.id = block.id;
//             widgetEl.dataset.type = 'gallery';
//             widgetEl.dataset.images = JSON.stringify(block.images || []);

//             // возьмём размер из ответа сервера (если есть), иначе оставим chosenSize
//             const finalSize = (block.size || chosenSize);
//             widgetEl.classList.remove('small','large');
//             widgetEl.classList.add(finalSize === 'large' ? 'large' : 'small');
//             widgetEl.dataset.size = finalSize;

//             // Сохраняем title в dataset, чтобы следующий open подтянул его
//             widgetEl.dataset.title = block.title || (titleInput ? titleInput.value || '' : '');
//             updateWidgetTitleElement(widgetEl, widgetEl.dataset.title || '');
//             attachInlineTitleListenersToWidget(widgetEl);

//             buildGalleryPreview(widgetEl, block.images || []);
//             closeModal(modal);
//             resetForm();

//             // чистим ссылку на optimistic виджет (чтобы GC и логика не путались)
//             optimisticWidget = null;
//         } catch (err) {
//             console.error(err);
//             showNotification('Ошибка при сохранении галереи');
//             if (optimisticWidget && optimisticWidget.parentNode) optimisticWidget.remove();
//         } finally {
//             isSaving = false;
//             saveBtn.disabled = false; 
//             saveBtn.classList.remove('disabled');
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

//     document.querySelectorAll('.widget[data-type="gallery"][data-id]').forEach(w => {
//         try {
//             const raw = w.dataset.images || '[]';
//             const arr = JSON.parse(raw);
//             buildGalleryPreview(w, Array.isArray(arr) ? arr : []);
//         } catch (e) {
//             console.warn('gallery: cannot parse dataset.images', e);
//         }
//     });
    
//     // только реальные (сохранённые) виджеты — у них есть data-id
//     document.querySelectorAll('.widget[data-type="gallery"][data-id]').forEach(w => {
//         updateWidgetTitleElement(w, w.dataset.title || '');
//         attachInlineTitleListenersToWidget(w);
//     });
// });