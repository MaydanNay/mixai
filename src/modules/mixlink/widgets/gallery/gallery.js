import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveGallery } from '/mixlink/widgets/block/siteManager.js';
/* Sortable уже подключён в main.html; используем глобально Sortable */

document.addEventListener('DOMContentLoaded', () => {
  const container = document.querySelector('.widget-container');
  const modal = document.getElementById('modal-gallery');
  if (!modal) return;

  const form = document.getElementById('gallery-form');
  const fileInput = document.getElementById('gallery-files-input');
  const addFilesBtn = document.getElementById('gallery-add-files');
  const previews = document.getElementById('gallery-previews');
  const blockIdInput = document.getElementById('gallery-block-id');
  const existingImagesInput = document.getElementById('gallery-existing-images');
  const saveBtn = document.getElementById('save-gallery-button');
  const deleteBtn = document.getElementById('delete-gallery-button');

  let controller = new AbortController();
  let isSaving = false;
  const MAX_FILES = 10;
  const MAX_SIZE = 10 * 1024 * 1024; // 10MB

  // internal state: images array in current order:
  // { tempId, id?, url, file?, isNew, isCover, caption, alt, uploadingProgress }
  let images = [];

  function uid() { return Math.random().toString(36).slice(2,9); }

  function resetForm() {
    controller = new AbortController();
    images = [];
    previews.innerHTML = '';
    existingImagesInput.value = '[]';
    blockIdInput.value = '';
    deleteBtn.style.display = 'none';
  }

  function makeCard(it) {
    const card = document.createElement('div');
    card.className = 'gallery-item';
    card.dataset.tempId = it.tempId;

    const img = document.createElement('img');
    img.src = it.url;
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
    star.innerHTML = it.isCover ? '★' : '☆';
    star.addEventListener('click', () => {
      images.forEach(i => i.isCover = (i.tempId === it.tempId));
      render();
    });

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'remove';
    remove.title = 'Удалить';
    remove.textContent = '✖';
    remove.addEventListener('click', () => {
      images = images.filter(x => x.tempId !== it.tempId);
      render();
    });

    actions.appendChild(star);
    actions.appendChild(remove);
    card.appendChild(actions);

    const meta = document.createElement('div');
    meta.className = 'meta';
    const captionInput = document.createElement('input');
    captionInput.type = 'text';
    captionInput.placeholder = 'Подпись (caption)';
    captionInput.value = it.caption || '';
    captionInput.style.flex = '1';
    captionInput.addEventListener('input', (e) => {
      it.caption = e.target.value;
    });

    const altInput = document.createElement('input');
    altInput.type = 'text';
    altInput.placeholder = 'alt';
    altInput.value = it.alt || '';
    altInput.style.width = '80px';
    altInput.addEventListener('input', (e) => {
      it.alt = e.target.value;
    });

    meta.appendChild(captionInput);
    meta.appendChild(altInput);
    card.appendChild(meta);

    if (it.isCover) {
      const badge = document.createElement('div');
      badge.className = 'cover-badge';
      badge.textContent = 'Основное';
      card.appendChild(badge);
    }

    const progress = document.createElement('div');
    progress.className = 'progress-bar';
    progress.style.width = (it.uploadingProgress || 0) + '%';
    card.appendChild(progress);

    return card;
  }

  function render() {
    previews.innerHTML = '';
    images.forEach(it => previews.appendChild(makeCard(it)));

    // reinit sortable
    if (window.Sortable) {
      Sortable.create(previews, {
        animation: 150,
        handle: '.drag-handle',
        onEnd: () => {
          const order = Array.from(previews.children).map(c => c.dataset.tempId);
          images = order.map(id => images.find(i => i.tempId === id));
        }
      });
    }
  }

  function populateFromWidget(widget) {
    resetForm();
    blockIdInput.value = widget.dataset.id || '';
    deleteBtn.style.display = widget.dataset.id ? 'block' : 'none';

    const existing = widget.dataset.images ? JSON.parse(widget.dataset.images) : []; // [{id,url,is_cover,caption,alt}]
    existing.forEach((it, idx) => {
      images.push({
        tempId: `existing-${uid()}`,
        id: it.id || null,
        url: it.url,
        isNew: false,
        isCover: Boolean(it.is_cover),
        caption: it.caption || '',
        alt: it.alt || ''
      });
    });

    if (!images.some(i => i.isCover) && images.length) images[0].isCover = true;
    render();
    openModal(modal);
  }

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
    const currentCount = images.length;
    if (currentCount + files.length > MAX_FILES) {
      showNotification(`Максимум ${MAX_FILES} файлов`);
      return;
    }

    files.forEach(f => {
      if (f.size > MAX_SIZE) {
        showNotification(`Файл ${f.name} слишком большой (max ${MAX_SIZE/1024/1024}MB)`);
        return;
      }
      const tempId = `new-${uid()}`;
      const reader = new FileReader();
      reader.onload = ev => {
        images.push({
          tempId,
          file: f,
          url: ev.target.result,
          isNew: true,
          isCover: images.length === 0,
          caption: '',
          alt: '',
          uploadingProgress: 0
        });
        render();
      };
      reader.readAsDataURL(f);
    });

    fileInput.value = '';
  });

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

    // Build metadata arrays in current order
    const existing_meta = [];
    const new_meta = []; // metadata for files in same order as appended
    const new_files = [];

    images.forEach(it => {
      if (it.isNew) {
        new_files.push(it.file);
        new_meta.push({ caption: it.caption || '', alt: it.alt || '', is_cover: !!it.isCover });
      } else {
        existing_meta.push({ id: it.id, url: it.url, caption: it.caption || '', alt: it.alt || '', is_cover: !!it.isCover });
      }
    });

    fd.append('existing_images', JSON.stringify(existing_meta));
    fd.append('image_meta', JSON.stringify(new_meta));
    fd.append('order', JSON.stringify(images.map(it => it.id || null)));

    // append files in same order
    new_files.forEach(f => fd.append('images', f));

    try {
      const block = await saveGallery(modal, fd, controller.signal);
      // update/create widget in DOM
      let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
      const template = container.querySelector('.widget.template[data-type="image"]') || container.querySelector('.widget.template[data-type="gallery"]');
      if (!widgetEl) {
        widgetEl = (template ? template.cloneNode(true) : document.createElement('div'));
        widgetEl.classList.remove('template');
        widgetEl.style.display = '';
        const divider = container.querySelector('.content-divider');
        container.insertBefore(widgetEl, divider);
      }

      widgetEl.dataset.id = block.id;
      widgetEl.dataset.type = 'gallery';
      widgetEl.dataset.images = JSON.stringify(block.images || []);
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

  // delete whole block
  deleteBtn.addEventListener('click', async () => {
    const blockId = blockIdInput.value;
    if (!blockId) return;
    if (!confirm('Удалить этот блок?')) return;
    try {
      const resp = await fetch(`/mixlink/delete_block`, {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: blockId })
      });
      if (!resp.ok) throw new Error('delete failed');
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
