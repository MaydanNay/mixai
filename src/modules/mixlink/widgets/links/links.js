document.addEventListener('DOMContentLoaded', () => {
    // 1) Кэшируем селекторы (может вернуть null)
    const widgets = document.querySelectorAll('.widget');
    const modal   = document.querySelector('#widget-modal');
    const closeModalButtons = document.querySelectorAll('.close-modal-button');
    const modalWrappers = document.querySelectorAll('.modal-wrapper');
    const modalBody = document.getElementById('modal-body');
    const linkWidgetContent = document.getElementById('link-widget-content');
    const savedLinksContainer = document.querySelector('.saved-links-container');
    const linkContainer = document.querySelector('.link-input-container');
    const initialField = document.querySelector('.custom-link-field');

    // Если нет базовой модалки (#widget-modal), выходим сразу
    if (!modal) return;

    //=== 2) Навешиваем click на каждый .widget только ОДИН раз ===
    widgets.forEach(widget => {
        widget.addEventListener('click', () => {
            // Прячем все открытые (на всякий случай)
            modalWrappers.forEach(mw => mw.classList.remove('active'));

            const widgetType = widget.dataset.type; // e.g. "block", "link", "shop" и т.д.
            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (!modalToShow) return;

            // Показываем нужную модалку
            modalToShow.classList.add('active');
            document.body.classList.add('modal-open');
            document.body.style.overflow = 'hidden';

            if ((widgetType === 'link' || widget.dataset.title === 'Ссылка') && linkWidgetContent && modalBody) {
                // Вкладка «Ссылки»
                modalBody.querySelector('h2').textContent = widget.dataset.title || 'Ссылка';
                linkWidgetContent.classList.remove('hidden');
                modalBody.querySelector('.default-content')?.classList.add('hidden');
                restoreLinkWidgetState();
            } else {
                // Для всех остальных виджетов: чистим области "<h2>…</h2> <p>…</p>"
                if (modalBody) {
                    linkWidgetContent.classList.add('hidden');
                    modalBody.innerHTML = `<h2>${widget.dataset.title || ''}</h2>
                                           <p>${widget.dataset.content || ''}</p>`;
                }
            }
        });
    });


    //=== 3) Закрытие модалки (крестик + клик вне контента) ===
    closeModalButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            modalWrappers.forEach(mw => mw.classList.remove('active'));
            document.body.classList.remove('modal-open');
            document.body.style.overflow = 'auto';
        });
    });

    modalWrappers.forEach(mw => {
        mw.addEventListener('click', e => {
            if (e.target === mw) {
                mw.classList.remove('active');
                document.body.classList.remove('modal-open');
                document.body.style.overflow = 'auto';
            }
        });
    });

    //=== 4) Если есть поле .custom-link-field, навешиваем на него input → updateIcon ===
    if (initialField) {
        initialField.addEventListener('input', () => {
            updateIcon(initialField);
        });
    }

    //=== 5) Если есть контейнер linkContainer, запускаем логику «Добавить/Сохранить ссылки» ===
    if (linkContainer) {
        setupLinkWidgetFunctionality();
        // Также, если есть уже сохранённые ссылки, сразу рендерим их
        renderSavedLinks();
    }


    // --------------- вспомогательные функции ---------------

    function setupLinkWidgetFunctionality() {
        const btnAdd = document.getElementById('add-link');
        const btnSave = document.getElementById('save-links');
        if (btnAdd && linkContainer) {
            btnAdd.addEventListener('click', () => {
                linkContainer.appendChild(createLinkInput());
                setupDragAndDrop();
                enforceMinimumInput();
            });
        }
        if (btnSave) {
            btnSave.addEventListener('click', () => {
                saveLinkWidgetState();
                renderSavedLinks();
            });
        }
    }

    let sortableInstance = null;
    function setupDragAndDrop() {
        if (!linkContainer) return;
        if (sortableInstance) sortableInstance.destroy();
        sortableInstance = new Sortable(linkContainer, {
            handle: '.drag-handle',
            animation: 150,
            onEnd: () => {
                saveLinkWidgetState();
                enforceMinimumInput();
            }
        });
    }

    function createLinkInput(link = '') {
        const linkInput = document.createElement('div');
        linkInput.classList.add('link-input');
        linkInput.innerHTML = `
            <span class="drag-handle">⋮⋮</span>
            <input type="text" placeholder="Вставьте ссылку" class="custom-link-field" value="${link}">
            <img src="" alt="Custom Link Icon" class="custom-link-icon hidden">
            <button type="button" class="remove-link-btn">✖</button>
        `;
        // Навешиваем input→updateIcon
        const fld = linkInput.querySelector('.custom-link-field');
        if (fld) {
            fld.addEventListener('input', () => updateIcon(fld));
        }
        // Кнопка удаления одного поля
        const rmBtn = linkInput.querySelector('.remove-link-btn');
        if (rmBtn) {
            rmBtn.addEventListener('click', () => {
                linkInput.remove();
                saveLinkWidgetState();
                enforceMinimumInput();
                renderSavedLinks();
            });
        }
        return linkInput;
    }

    function updateIcon(inputField) {
        const imgEl = inputField.nextElementSibling;
        if (!imgEl) return;
        imgEl.src = getPlatformIcon(inputField.value);
        imgEl.classList.remove('hidden');
    }

    function getPlatformIcon(url) {
        const platforms = {
            youtube: '/mixlink/widgets/images/youtube.png',
            pinterest: '/mixlink/widgets/images/pinterest.png',
            x: '/mixlink/widgets/images/x.png',
            instagram: '/mixlink/widgets/images/instagram.png',
            whatsapp: '/mixlink/widgets/images/whatsapp.png',
            telegram: '/mixlink/widgets/images/telegram.png',
            artstation: '/mixlink/widgets/images/artstation.png',
            behance: '/mixlink/widgets/images/behance.png',
            facebook: '/mixlink/widgets/images/facebook.png',
            spotify: '/mixlink/widgets/images/spotify.png',
            tiktok: '/mixlink/widgets/images/tiktok.png',
            default: '/mixlink/widgets/images/link.png'
        };
        for (const key in platforms) {
            if (url.includes(key)) return platforms[key];
        }
        return platforms.default;
    }

    function restoreLinkWidgetState() {
        if (!linkContainer) return;
        linkContainer.innerHTML = '';
        if (!window.linkWidgetState || window.linkWidgetState.length === 0) {
            const emptyIn = createLinkInput('');
            linkContainer.appendChild(emptyIn);
            hideRemoveButton(emptyIn);
        } else {
            window.linkWidgetState.forEach(item => {
                const li = createLinkInput(item.url);
                linkContainer.appendChild(li);
                const fld = li.querySelector('.custom-link-field');
                if (fld) updateIcon(fld);
            });
        }
        setupDragAndDrop();
        enforceMinimumInput();
    }

    function saveLinkWidgetState() {
        if (!linkContainer) return;
        window.linkWidgetState = [];
        linkContainer.querySelectorAll('.link-input').forEach(div => {
            const val = div.querySelector('input')?.value.trim();
            if (val) {
                let title = val;
                try {
                    title = new URL(val).hostname;
                } catch (_) {}
                window.linkWidgetState.push({ title, url: val });
            }
        });
        const hiddenLinksField = document.getElementById('links-field');
        if (hiddenLinksField) {
            hiddenLinksField.value = JSON.stringify(window.linkWidgetState);
        }
    }

    function renderSavedLinks() {
        if (!savedLinksContainer) return;
        savedLinksContainer.innerHTML = '';
        if (!window.linkWidgetState) return;
        window.linkWidgetState.forEach(item => {
            const a = document.createElement('a');
            a.href = item.url;
            a.target = '_blank';
            a.classList.add('saved-link');

            const img = document.createElement('img');
            img.src = getPlatformIcon(item.url);
            img.alt = 'Link Icon';
            img.classList.add('link-icon');

            a.appendChild(img);
            savedLinksContainer.appendChild(a);
        });
        updateIconLayout();
    }

    function updateIconLayout() {
        if (!savedLinksContainer) return;
        const icons = Array.from(savedLinksContainer.children);
        const maxPerRow = [8, 7];
        let curCount = 0, rowIdx = 0;

        // Отсоединяем наблюдатель, чистим, перестраиваем
        observer.disconnect();
        savedLinksContainer.innerHTML = '';

        let rowDiv = document.createElement('div');
        rowDiv.classList.add('icon-row');
        savedLinksContainer.appendChild(rowDiv);

        icons.forEach(icon => {
            rowDiv.appendChild(icon);
            curCount++;
            if (curCount >= maxPerRow[rowIdx % 2]) {
                rowDiv = document.createElement('div');
                rowDiv.classList.add('icon-row');
                savedLinksContainer.appendChild(rowDiv);
                curCount = 0;
                rowIdx++;
            }
        });

        observer.observe(savedLinksContainer, { childList: true });
    }

    const observer = new MutationObserver(() => {
        updateIconLayout();
    });
    if (savedLinksContainer) {
        observer.observe(savedLinksContainer, { childList: true });
        updateIconLayout();
    }

    function enforceMinimumInput() {
        if (!linkContainer) return;
        const allInputs = Array.from(linkContainer.querySelectorAll('.link-input'));
        if (allInputs.length === 1) {
            hideRemoveButton(allInputs[0]);
        } else {
            allInputs.forEach(div => showRemoveButton(div));
        }
    }
    function hideRemoveButton(div) {
        const btn = div.querySelector('.remove-link-btn');
        if (btn) btn.style.display = 'none';
    }
    function showRemoveButton(div) {
        const btn = div.querySelector('.remove-link-btn');
        if (btn) btn.style.display = 'inline-flex';
    }
});
