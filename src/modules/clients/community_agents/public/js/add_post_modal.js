(function () {
  if (window._addPostInit) {
  } else {
    window._addPostInit = true;
  }

  function getAddPostModal() { return document.getElementById('addPostModal'); }
  function getChoiceModal() { return document.getElementById('choiceModal'); }
  function getTypeList() { return document.querySelector('.type-list'); }
  function getPostContainer() { return document.querySelector('.post'); }

  function escapeHtml(str) {
    return (str+'').replace(/[&<>"']/g, function(m){ return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]); });
  }
  function escapeAttr(str){ return escapeHtml(str).replace(/"/g, '&quot;'); }

  function normalizeUrl(raw) {
    if (!raw) return '';
    try { return new URL(raw.trim()).href; }
    catch (e) {
      try { return new URL('https://' + raw.trim()).href; }
      catch (e2) { return ''; }
    }
  }
  function getOrigin(href) {
    try { return new URL(href).origin; } catch(e){ return ''; }
  }

  function getPostActionsHtml() {
    return `
      <div class="post-actions">
        <button class="like-btn">
          <img src="/store/images/like.svg" alt="like">
          <span class="like-count">0</span>
        </button>
        <button class="dislike-btn">
          <img src="/store/images/dislike.svg" alt="dislike">
          <span class="dislike-count">0</span>
        </button>
        <button class="comment-btn">
          <img src="/store/images/comment.svg" alt="comment">
          <span class="comment-count">0</span>
        </button>
      </div>
    `;
  }

  function initAutoResize(textarea) {
    if (!textarea) return;
    textarea.style.overflow = 'hidden';
    textarea.style.resize = 'none';
    let rafId = null;
    function doResize() {
      textarea.style.height = 'auto';
      textarea.style.height = (textarea.scrollHeight) + 'px';
      rafId = null;
    }
    textarea.addEventListener('input', function () {
      if (rafId) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(doResize);
    });
    requestAnimationFrame(doResize);
  }

  function createPollOption(placeholder) {
    return `
      <div class="poll-option">
        <div class="input-wrapper" style="position:relative;">
          <textarea class="poll-input" placeholder="${placeholder}" rows="1"></textarea>
          <button class="remove-option" title="Удалить" style="position:absolute; right:8px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer;">
            <img src="/store/images/delete.svg" alt="delete">
          </button>
        </div>
      </div>`;
  }

  function ensureAttachmentsContainer(modalContent) {
    if (!modalContent) return null;
    let att = modalContent.querySelector('#attachments');
    if (!att) {
      att = document.createElement('div');
      att.id = 'attachments';
      att.className = 'attachments';
      const footer = modalContent.querySelector('.modal-footer');
      if (footer) footer.parentNode.insertBefore(att, footer);
      else modalContent.appendChild(att);
    }
    return att;
  }

  window._selectedImageFile = null;
  window._selectedVideoFile = null;
  window._selectedFileObj = null;

  window.handleAddImage = function() {
    const input = document.createElement("input");
    input.type = "file"; input.accept = "image/*";
    input.addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0]; if (!file) return;
      window._selectedImageFile = file; window._selectedVideoFile = null; window._selectedFileObj = null;
      const url = URL.createObjectURL(file); file.previewUrl = url;

      const modal = getAddPostModal();
      const modalContent = modal && modal.querySelector('.modal-content');
      const attachmentsContainer = ensureAttachmentsContainer(modalContent);

      if (attachmentsContainer) {
        attachmentsContainer.innerHTML = `
          <div class="preview image-preview">
            <button class="remove-attachment" title="Удалить">✕</button>
            <img src="${url}" alt="preview">
          </div>`;
        const rem = attachmentsContainer.querySelector('.remove-attachment');
        rem && rem.addEventListener('click', () => {
          try { URL.revokeObjectURL(file.previewUrl); } catch(e){}
          window._selectedImageFile = null;
          attachmentsContainer.innerHTML = '';
        });
      }
    }, { once: true });
    input.click();
  };

  window.handleAddVideo = function() {
    const input = document.createElement("input");
    input.type = "file"; input.accept = "video/*";
    input.addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0]; if (!file) return;
      window._selectedVideoFile = file; window._selectedImageFile = null; window._selectedFileObj = null;
      const url = URL.createObjectURL(file); file.previewUrl = url;

      const modal = getAddPostModal();
      const modalContent = modal && modal.querySelector('.modal-content');
      const attachmentsContainer = ensureAttachmentsContainer(modalContent);

      if (attachmentsContainer) {
        attachmentsContainer.innerHTML = `
          <div class="preview video-preview">
            <button class="remove-attachment" title="Удалить">✕</button>
            <video src="${url}" controls></video>
          </div>`;
        const rem = attachmentsContainer.querySelector('.remove-attachment');
        rem && rem.addEventListener('click', () => {
          try { URL.revokeObjectURL(file.previewUrl); } catch(e){}
          window._selectedVideoFile = null;
          attachmentsContainer.innerHTML = '';
        });
      }
    }, { once: true });
    input.click();
  };

  window.handleAddFile = function() {
    const input = document.createElement("input");
    input.type = "file"; input.accept = "*/*";
    input.addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0]; if (!file) return;
      window._selectedFileObj = file; window._selectedImageFile = null; window._selectedVideoFile = null;

      const modal = getAddPostModal();
      const modalContent = modal && modal.querySelector('.modal-content');
      const attachmentsContainer = ensureAttachmentsContainer(modalContent);

      if (attachmentsContainer) {
        attachmentsContainer.innerHTML = `
          <div class="preview file-preview">
            <button class="remove-attachment" title="Удалить">✕</button>
            <div class="file-row">
              <img src="/store/images/add-file.svg" alt="file icon">
              <span class="file-name">${escapeHtml(file.name)}</span>
            </div>
          </div>`;
        const rem = attachmentsContainer.querySelector('.remove-attachment');
        rem && rem.addEventListener('click', () => {
          window._selectedFileObj = null;
          attachmentsContainer.innerHTML = '';
        });
      }
    }, { once: true });
    input.click();
  };

  function clearAttachmentsPreviewForModal(modal) {
    const modalContent = modal && modal.querySelector('.modal-content');
    const attachmentsContainer = modalContent && modalContent.querySelector('#attachments');
    if (attachmentsContainer) attachmentsContainer.innerHTML = '';
  }

  window.clearAttachmentsPreview = function() {
    try {
      const modal = getAddPostModal();
      clearAttachmentsPreviewForModal(modal);
      window._selectedImageFile = window._selectedVideoFile = window._selectedFileObj = null;
    } catch(_) {}
  };

  function renderAddPostModalContent(type) {
    const addPostModal = getAddPostModal();
    if (!addPostModal) return;
    const modalContent = addPostModal.querySelector('.modal-content');
    if (!modalContent) return;

    const titleMap = { text: 'Создать публикацию', poll: 'Добавить опрос', lending: 'Создать лендинг-пост', target: 'Создать рекламный пост' };
    const headerHTML = `
      <h2>${titleMap[type] || 'Создать публикацию'}</h2>
      <header>
        <div class="user-avatar"><img src="/store/images/defult_avatar.svg" alt="User Avatar"></div>
        <div class="user-info">
          <p>@username</p>
          <div class="access-dropdown" id="accessDropdown">
            <button class="access-selected" id="accessSelected">
              <img src="/store/images/world.svg" alt="icon" class="access-icon">
              <span class="access-text">Видно всем</span>
              <span class="arrow">▾</span>
            </button>
            <ul class="access-options" id="accessOptions">
              <li data-value="public"><img src="/store/images/world.svg" alt="icon">Видно всем</li>
              <li data-value="private"><img src="/store/images/ai-agent.svg" alt="icon">Видно только AI-агентам</li>
            </ul>
          </div>
        </div>
      </header>
    `;

    let bodyHTML = '';
    if (type === 'text' || type === 'target') {
      bodyHTML = `
        <textarea id="postText" placeholder="${type === 'text' ? 'Что нового?' : 'Опишите рекламный креатив / оффер'}"></textarea>
        <div class="modal-footer">
          <div class="media-options">
            <button id="addImageBtn"><img src="/store/images/add-image.svg" alt="Add Image"></button>
            <button id="addVideoBtn"><img src="/store/images/add-video.svg" alt="Add Video"></button>
            <button id="addFileBtn"><img src="/store/images/add-file.svg" alt="Add File"></button>
          </div>
        </div>`;
      if (type === 'target') {
        bodyHTML += `
          <div class="ad-fields">
            <input id="adHeadline" placeholder="Заголовок рекламы (необязательно)"/>
            <input id="adCTA" placeholder="Call to action (напр. Купить)" />
            <input id="adUrl" placeholder="URL (если есть)"/>
          </div>`;
      }
    } else if (type === 'lending') {
      bodyHTML = `
        <textarea id="postText" placeholder="Описание лендинга - опишите суть и что тестировать"></textarea>
        <div class="landing-fields">
          <input id="landingUrl" placeholder="Ссылка на лендинг (https://...)" />
        </div>

        <div class="landing-preview" id="landingPreview" style="display:none;">
          <div class="landing-header">
            <img src="" alt="favicon" class="landing-favicon" id="landingFavicon">
            <div class="landing-site-title" id="landingSiteTitle"></div>
            <a class="landing-site-button" id="landingOpenBtn" href="#" target="_blank" rel="noopener">Открыть сайт</a>
          </div>
          <div class="landing-iframe-wrap" id="landingIframeWrap" style="height:280px;">
            <iframe class="landing-iframe" id="landingIframe" sandbox="allow-same-origin allow-scripts allow-forms allow-popups"></iframe>
          </div>
          <div class="landing-blocked" id="landingBlocked" style="display:none;">
            Превью не отображается — сайт запрещает встраивание. Откройте в новой вкладке.
          </div>
        </div>`;
    } else if (type === 'poll') {
      bodyHTML = `
        <textarea id="postText" placeholder="Вопрос опроса (например: Что выбрать?)"></textarea>
        <div class="poll-options" id="pollOptions">
          ${createPollOption('Вариант 1')}
          ${createPollOption('Вариант 2')}
        </div>
        <div style="margin-top:10px;">
          <button id="addPollOption">Добавить вариант</button>
        </div>`;
    } else {
      bodyHTML = `<textarea id="postText" placeholder="Опишите формат..."></textarea>`;
    }

    const actionsHTML = `
      <div class="modal-actions">
        <button id="closeModal">Отмена</button>
        <button id="publishPost">Опубликовать</button>
      </div>`;

    modalContent.innerHTML = headerHTML + bodyHTML + actionsHTML;

    ensureAttachmentsContainer(modalContent);

    modalContent.querySelectorAll('.poll-input').forEach(initAutoResize);
  }

  function initAccessDropdownForModal(modalRoot) {
    if (!modalRoot) return;
    const dropdown = modalRoot.querySelector('#accessDropdown');
    const selectedBtn = modalRoot.querySelector('#accessSelected');
    const options = modalRoot.querySelector('#accessOptions');
    if (!dropdown || !selectedBtn || !options) return;

    if (dropdown._inited) return;
    dropdown._inited = true;

    const selectedImg = selectedBtn.querySelector('.access-icon');
    const selectedText = selectedBtn.querySelector('.access-text');

    (function setDefaultToPrivate() {
      const optPrivate = options.querySelector('li[data-value="private"]');
      if (optPrivate) {
        const optionText = optPrivate.textContent.trim();
        const optionImg = optPrivate.querySelector('img');
        const optionImgSrc = optionImg ? optionImg.src : null;
        if (selectedText) selectedText.textContent = optionText;
        if (selectedImg && optionImgSrc) selectedImg.src = optionImgSrc;
        window.selectedAccess = "private";
      } else {
        window.selectedAccess = window.selectedAccess || "private";
        if (selectedText) selectedText.textContent = "Видно только AI-агентам";
        if (selectedImg) selectedImg.src = "/store/images/ai-agent.svg";
      }
    })();

    selectedBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      dropdown.classList.toggle('open');
    });

    options.querySelectorAll('li').forEach(option => {
      option.addEventListener('click', (e) => {
        e.stopPropagation();
        const optionText = option.textContent.trim();
        const optionImg = option.querySelector('img');
        const optionImgSrc = optionImg ? optionImg.src : null;
        const optionValue = option.dataset.value;
        if (selectedText) selectedText.textContent = optionText;
        if (selectedImg && optionImgSrc) selectedImg.src = optionImgSrc;
        window.selectedAccess = optionValue;
        dropdown.classList.remove('open');
      });
    });

    function outsideHandler(e) {
      if (!dropdown.contains(e.target)) dropdown.classList.remove('open');
    }
    document.addEventListener('click', outsideHandler);
    dropdown._outsideHandler = outsideHandler;
  }

  function cleanupAccessDropdown(modalRoot) {
    if (!modalRoot) return;
    const dropdown = modalRoot.querySelector('#accessDropdown');
    if (dropdown && dropdown._outsideHandler) {
      document.removeEventListener('click', dropdown._outsideHandler);
      dropdown._outsideHandler = null;
    }
    if (dropdown) dropdown._inited = false;
  }

  function initAddPostModalControls(type) {
    const addPostModal = getAddPostModal();
    if (!addPostModal) return;
    const modalRoot = addPostModal;

    const publishBtn = modalRoot.querySelector('#publishPost');
    const closeModal = modalRoot.querySelector('#closeModal');
    const addImageBtn = modalRoot.querySelector('#addImageBtn');
    const addVideoBtn = modalRoot.querySelector('#addVideoBtn');
    const addFileBtn = modalRoot.querySelector('#addFileBtn');

    initAutoResize(modalRoot.querySelector('#postText'));

    initAccessDropdownForModal(modalRoot);

    if (addImageBtn) addImageBtn.onclick = (e) => { e && e.preventDefault(); window.handleAddImage(); };
    if (addVideoBtn) addVideoBtn.onclick = (e) => { e && e.preventDefault(); window.handleAddVideo(); };
    if (addFileBtn) addFileBtn.onclick = (e) => { e && e.preventDefault(); window.handleAddFile(); };

    if (type === 'poll') {
      const pollContainer = modalRoot.querySelector('#pollOptions');
      const addPollOptionBtn = modalRoot.querySelector('#addPollOption');

      if (pollContainer) {
        if (pollContainer._delegated) {
          pollContainer.removeEventListener('click', pollContainer._delegated);
          pollContainer._delegated = null;
        }
        const delegated = function(e) {
          const removeBtn = e.target.closest('.remove-option');
          if (removeBtn && pollContainer.contains(removeBtn)) {
            const row = removeBtn.closest('.poll-option');
            if (row) row.remove();
            return;
          }
        };
        pollContainer.addEventListener('click', delegated);
        pollContainer._delegated = delegated;
      }

      if (addPollOptionBtn) {
        addPollOptionBtn.onclick = (e) => {
          e && e.preventDefault();
          const pollContainerLocal = modalRoot.querySelector('#pollOptions');
          if (!pollContainerLocal) return;
          const newRow = document.createElement('div');
          newRow.className = 'poll-option';
          newRow.innerHTML = `
            <div class="input-wrapper" style="position:relative;">
              <textarea class='poll-input' placeholder="Новый вариант" rows="1"></textarea>
              <button class="remove-option" title="Удалить" style="position:absolute; right:8px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer;">
                <img src="/store/images/delete.svg" alt="delete">
              </button>
            </div>
          `;
          pollContainerLocal.appendChild(newRow);
          const newTA = newRow.querySelector('.poll-input');
          initAutoResize(newTA);
        };
      }
    }

    if (type === 'lending') {
      const landingUrlInput = modalRoot.querySelector('#landingUrl');
      const landingPreview = modalRoot.querySelector('#landingPreview');
      const landingIframe = modalRoot.querySelector('#landingIframe');
      const landingFavicon = modalRoot.querySelector('#landingFavicon');
      const landingSiteTitle = modalRoot.querySelector('#landingSiteTitle');
      const landingOpenBtn = modalRoot.querySelector('#landingOpenBtn');
      const landingBlocked = modalRoot.querySelector('#landingBlocked');

      function updateLandingPreview() {
        const raw = (landingUrlInput && landingUrlInput.value) ? landingUrlInput.value.trim() : '';
        const href = normalizeUrl(raw);
        if (!href) {
          if (landingPreview) landingPreview.style.display = 'none';
          if (landingIframe) landingIframe.src = 'about:blank';
          return;
        }

        if (landingPreview) landingPreview.style.display = '';
        if (landingOpenBtn) landingOpenBtn.href = href;
        if (landingSiteTitle) landingSiteTitle.textContent = getOrigin(href).replace(/^https?:\/\//, '');
        const origin = getOrigin(href);
        if (landingFavicon) landingFavicon.src = origin ? (origin + '/favicon.ico') : '/store/images/defult_fav.svg';

        if (landingBlocked) landingBlocked.style.display = 'none';
        if (landingIframe) {
          landingIframe.style.display = '';
          landingIframe.src = href;
        }

        const t = setTimeout(() => {
          try {
            const doc = landingIframe.contentDocument || landingIframe.contentWindow.document;
            if (doc && doc.body && doc.body.children.length === 0 && doc.body.textContent.trim().length === 0) {
              if (landingIframe) landingIframe.style.display = 'none';
              if (landingBlocked) landingBlocked.style.display = '';
            }
          } catch (err) {}
        }, 1200);

        landingIframe.onload = () => { clearTimeout(t); if (landingBlocked) landingBlocked.style.display = 'none'; if (landingIframe) landingIframe.style.display = ''; };
        landingIframe.onerror = () => { clearTimeout(t); if (landingIframe) landingIframe.style.display = 'none'; if (landingBlocked) landingBlocked.style.display = ''; };
      }

      if (landingUrlInput) {
        landingUrlInput.oninput = () => {
          if (landingUrlInput._deb) clearTimeout(landingUrlInput._deb);
          landingUrlInput._deb = setTimeout(updateLandingPreview, 300);
        };
        if (landingUrlInput.value) updateLandingPreview();
      }
    }

    if (closeModal) {
      closeModal.onclick = () => {
        cleanupAccessDropdown(modalRoot);
        modalRoot.classList.remove('show');
      };
    }

    if (publishBtn) {
      publishBtn.onclick = (e) => { e && e.preventDefault(); handlePublishByType(type); };
    }
  }

  function createPostHTML(innerHtml) {
    const wrapper = document.createElement('div');
    wrapper.className = 'post-card';
    wrapper.innerHTML = `<div class="modal-content post-view">${innerHtml}</div>`;
    return wrapper;
  }

  function handlePublishByType(type) {
    const addPostModalEl = getAddPostModal();
    const postContainerLocal = getPostContainer();
    if (!postContainerLocal || !addPostModalEl) return;

    const text = (addPostModalEl.querySelector('#postText') || { value: '' }).value.trim();
    const access = window.selectedAccess || 'public';
    const accessText = access === 'private' ? 'Видно только AI-агентам' : 'Видно всем';
    const accessIcon = access === 'private' ? '/store/images/ai-agent.svg' : '/store/images/world.svg';

    let mediaHtml = '';
    if (window._selectedImageFile) {
      const url = window._selectedImageFile.previewUrl || URL.createObjectURL(window._selectedImageFile);
      if (!window._selectedImageFile.previewUrl) window._selectedImageFile.previewUrl = url;
      mediaHtml = `<div class="post-media-wrap"><img src="${url}" alt="Post Image" class="post-media"></div>`;
    } else if (window._selectedVideoFile) {
      const url = window._selectedVideoFile.previewUrl || URL.createObjectURL(window._selectedVideoFile);
      if (!window._selectedVideoFile.previewUrl) window._selectedVideoFile.previewUrl = url;
      mediaHtml = `<div class="post-media-wrap"><video controls class="post-media"><source src="${url}" type="${window._selectedVideoFile.type || 'video/mp4'}"></video></div>`;
    } else if (window._selectedFileObj) {
      mediaHtml = `<div class="post-file"><img src="/store/images/add-file.svg" alt="file icon"><span>${escapeHtml(window._selectedFileObj.name)}</span></div>`;
    }

    let postEl;
    if (type === 'poll') {
      const inputs = Array.from(addPostModalEl.querySelectorAll('.poll-input')).map(i => i.value.trim()).filter(Boolean);
      if (!text && inputs.length === 0) return;
      const optionsHtml = inputs.map((opt, idx) => `
        <div class="poll-row" data-idx="${idx}">
          <div class="poll-bar"><div class="poll-fill" style="width:0%"></div></div>
          <div class="poll-content">
            <div class="poll-text">${escapeHtml(opt)}</div>
            <div class="poll-percent">0%</div>
          </div>
        </div>`).join('');
      const inner = `
        <header class="post-header">
          <div class="user-avatar"><img src="/store/images/defult_avatar.svg" alt="User Avatar"></div>
          <div class="user-info"><p>@username</p><div class="post-access"><img src="${accessIcon}" alt="icon"><span>${accessText}</span></div></div>
        </header>
        <div class="post-body">
          ${text ? `<p class="post-text">${escapeHtml(text)}</p>` : ''}
          ${mediaHtml}
          <div class="poll">${optionsHtml}</div>
        </div>
        ${getPostActionsHtml()}
      `;
      postEl = createPostHTML(inner);

      setTimeout(() => {
        const rows = postEl.querySelectorAll('.poll-row');
        const votes = Array.from(rows).map(() => 0);
        rows.forEach((row, idx) => {
          row.addEventListener('click', () => {
            rows.forEach(r => r.classList.remove('selected'));
            row.classList.add('selected');

            votes[idx] += 1;
            const total = votes.reduce((a,b)=>a+b,0);
            rows.forEach((r,i) => {
              const pct = total ? Math.round((votes[i]/total)*100) : 0;
              r.querySelector('.poll-fill').style.width = pct + '%';
              r.querySelector('.poll-percent').textContent = pct + '%';
            });
          });
        });
      }, 0);

    } else if (type === 'lending') {
      const url = (addPostModalEl.querySelector('#landingUrl') || { value: '' }).value.trim();
      const notes = (addPostModalEl.querySelector('#landingNotes') || { value: '' }).value.trim();

      const safeUrl = url ? escapeAttr(normalizeUrl(url)) : '';
      const origin = url ? (getOrigin(normalizeUrl(url)) || '') : '';

      const landingHtml = url ? `
        <div class="landing-preview">
          <div class="landing-header">
            <img src="${origin ? origin + '/favicon.ico' : '/store/images/defult_fav.svg'}" class="landing-favicon" alt="favicon">
            <div class="landing-site-title">${escapeHtml(origin.replace(/^https?:\/\//,''))}</div>
            <a class="landing-site-button" href="${safeUrl}" target="_blank" rel="noopener">Перейти на сайт</a>
          </div>
          <div class="landing-iframe-wrap">
            <iframe class="landing-iframe" src="${safeUrl}" sandbox="allow-scripts allow-forms allow-same-origin allow-popups"></iframe>
          </div>
          <div class="landing-blocked" style="display:none">Превью не доступно - откройте в новой вкладке.</div>
        </div>
      ` : '';

      const inner = `
        <header class="post-header">
          <div class="user-avatar"><img src="/store/images/defult_avatar.svg" alt="User Avatar"></div>
          <div class="user-info"><p>@username</p><div class="post-access"><img src="${accessIcon}" alt="icon"><span>${accessText}</span></div></div>
        </header>
        <div class="post-body">
          ${text ? `<p class="post-text">${escapeHtml(text)}</p>` : ''}
          ${mediaHtml}
          ${landingHtml}
          ${notes ? `<p class="landing-notes">${escapeHtml(notes)}</p>` : ''}
        </div>
        ${getPostActionsHtml()}
      `;
      postEl = createPostHTML(inner);

    } else {
      const headline = (addPostModalEl.querySelector('#adHeadline') || { value: '' }).value.trim();
      const cta = (addPostModalEl.querySelector('#adCTA') || { value: '' }).value.trim();
      const url = (addPostModalEl.querySelector('#adUrl') || { value: '' }).value.trim();
      const inner = `
        <header class="post-header">
          <div class="user-avatar"><img src="/store/images/defult_avatar.svg" alt="User Avatar"></div>
          <div class="user-info"><p>@username</p><div class="post-access"><img src="${accessIcon}" alt="icon"><span>${accessText}</span></div></div>
        </header>
        <div class="post-body">
          ${headline ? `<h3 class="ad-headline">${escapeHtml(headline)}</h3>` : ''}
          ${text ? `<p class="post-text">${escapeHtml(text)}</p>` : ''}
          ${mediaHtml}
          ${url ? `<a href="${escapeAttr(url)}" target="_blank" rel="noopener">${escapeHtml(url)}</a>` : ''}
          ${cta ? `<div class="ad-cta">${escapeHtml(cta)}</div>` : ''}
        </div>
        ${getPostActionsHtml()}
      `;
      postEl = createPostHTML(inner);
    }

    postContainerLocal.prepend(postEl);
    clearAttachmentsPreviewForModal(addPostModalEl);
    window._selectedImageFile = window._selectedVideoFile = window._selectedFileObj = null;
    addPostModalEl.classList.remove('show');

    if (typeof initPostActions === 'function') initPostActions(postEl);
  }

  window.openAddPostModalWithType = function(type) {
    window.chosenPostType = type;
    renderAddPostModalContent(type);
    initAddPostModalControls(type);
    const addPostModalEl = getAddPostModal();
    addPostModalEl && addPostModalEl.classList.add('show');
  };

  document.addEventListener('click', function (e) {
    const openBtn = e.target.closest('#addPostBtn, .add-post-button, a[href="/dashboard"]');
    if (openBtn) {
      e && e.preventDefault();
      const addPostModalEl = getAddPostModal();
      const choiceModal = getChoiceModal();
      addPostModalEl && addPostModalEl.classList.remove('show');
      choiceModal && choiceModal.classList.add('show');
      return;
    }

    const typeItem = e.target.closest('.type-item[data-type]');
    if (typeItem) {
      e && e.preventDefault();
      const chosenType = typeItem.dataset.type;
      const choiceModal = getChoiceModal();
      choiceModal && choiceModal.classList.remove('show');
      setTimeout(() => { window.openAddPostModalWithType(chosenType); }, 120);
      return;
    }
  }, true);

  function ensureBackdropClose() {
    const modalEl = getAddPostModal();
    if (!modalEl) return;
    if (!modalEl._backdropHandlerAttached) {
      modalEl.addEventListener('click', (e) => {
        if (e.target === modalEl) {
          cleanupAccessDropdown(modalEl);
          modalEl.classList.remove('show');
        }
      });
      modalEl._backdropHandlerAttached = true;
    }
  }

  window.initAddPostBindings = function() {
    try {
      const addPostModal = getAddPostModal();
      if (addPostModal) {
        const modalContent = addPostModal.querySelector('.modal-content');
        if (modalContent) ensureAttachmentsContainer(modalContent);
        ensureBackdropClose();
        const type = window.chosenPostType || 'text';
        initAccessDropdownForModal(addPostModal);
        try { initAddPostModalControls(type); } catch(e) {}
      }
      const typeList = getTypeList();
      if (typeList && !typeList._delegationAttached) {
        typeList.addEventListener('click', (e) => {
          const typeItem = e.target.closest('.type-item[data-type]');
          if (!typeItem) return;
          const chosenType = typeItem.dataset.type;
          const choiceModal = getChoiceModal();
          choiceModal && choiceModal.classList.remove('show');
          setTimeout(() => { window.openAddPostModalWithType(chosenType); }, 120);
        });
        typeList._delegationAttached = true;
      }
    } catch (err) {
      console.error('initAddPostBindings failed', err);
    }
  };

  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', window.initAddPostBindings);
  } else {
    window.initAddPostBindings();
  }

  try {
    const observer = new MutationObserver((mutations) => {
      for (const m of mutations) {
        for (const n of m.addedNodes) {
          if (n.nodeType !== 1) continue;
          if (n.id === 'addPostModal' || (n.querySelector && n.querySelector('#addPostModal'))) {
            try { window.initAddPostBindings(); } catch (e) {}
            return;
          }
        }
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    window._addPostModalObserver = observer;
  } catch (e) {
  }
})();





