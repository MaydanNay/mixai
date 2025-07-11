import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('.widget-container');
    const template = container.querySelector('.widget.template[data-type="link"]');
    const modalWrapper = document.getElementById('modal-link');
    const modal = modalWrapper.querySelector('.modal');
    const modalBody = document.getElementById('modal-body');
    const linkWidgetContent = document.getElementById('link-widget-content');
    const defaultContent = modalBody.querySelector('.default-content');
    const closeModalBtn = modalWrapper.querySelector('.close-modal-button');
    const linkContainer = modalWrapper.querySelector('.link-input-container');
    const savedLinksContainer = modalWrapper.querySelector('.saved-links-container') || document.createElement('div');
    const addLinkBtn = modalWrapper.querySelector('#add-link');
    const saveLinksBtn = modalWrapper.querySelector('#save-links');
    const linksField = modalWrapper.querySelector('#links-field');
    const spinnerHtml = '<div class="loading-spinner"></div>';

    let sortableInstance = null;
    let controller = new AbortController();

    // Создаёт новый input-блок
    function createLinkInput(link = '') {
        const div = document.createElement('div');
        div.className = 'link-input';
        div.innerHTML = `
            <span class="drag-handle-link">⋮⋮</span>
            <input type="text" class="custom-link-field" placeholder="Вставьте ссылку" value="${link}">
            <img src="" alt="icon" class="custom-link-icon hidden">
            <button type="button" class="remove-link-btn">✖</button>
        `;
        const input = div.querySelector('.custom-link-field');
        const icon = div.querySelector('.custom-link-icon');
        const removeBtn = div.querySelector('.remove-link-btn');

        input.addEventListener('input', () => {
            const url = input.value.trim();
            icon.src = getPlatformIcon(url);
            icon.classList.toggle('hidden', !url);
        });

        removeBtn.addEventListener('click', () => {
            div.remove();
            saveState();
            enforceMinInputs();
            renderSavedLinks();
        });

        return div;
    }

    // Иконки по ключевым словам
    function getPlatformIcon(url) {
        const map = {
            youtube: '/mixlink/widgets/images/youtube.png',
            instagram: '/mixlink/widgets/images/instagram.png',
            telegram: '/mixlink/widgets/images/telegram.png',
            whatsapp: '/mixlink/widgets/images/whatsapp.png',
            pinterest: '/mixlink/widgets/images/pinterest.png',
            tiktok: '/mixlink/widgets/images/tiktok.png',
            default: '/mixlink/widgets/images/link.png',
        };
        for (let key in map) {
            if (key !== 'default' && url.includes(key)) return map[key];
        }
        return map.default;
    }

    // Восстанавливает поля из window.linkWidgetState
    function restoreState() {
        linkContainer.innerHTML = '';
        const state = window.linkWidgetState || [];
        if (state.length === 0) {
            linkContainer.appendChild(createLinkInput());
        } else {
            state.forEach(({ url }) => {
                linkContainer.appendChild(createLinkInput(url));
            });
        }
        setupDragDrop();
        enforceMinInputs();
    }

    // Сохраняет в window.linkWidgetState и в скрытое поле
    function saveState() {
        const state = [];
        linkContainer.querySelectorAll('.link-input').forEach(div => {
            const url = div.querySelector('input').value.trim();
            if (url) {
                let title = url;
                try { title = new URL(url).hostname; } catch {}
                state.push({ title, url });
            }
        });
        window.linkWidgetState = state;
        linksField.value = JSON.stringify(state);
    }

    // Рендерит уже сохранённые (после сохранения на сервере) ссылки
    function renderSavedLinks() {
        savedLinksContainer.innerHTML = '';
        (window.linkWidgetState || []).forEach(({ url }) => {
            const a = document.createElement('a');
            a.href = url; a.target = '_blank'; a.className = 'saved-link';
            const img = document.createElement('img');
            img.src = getPlatformIcon(url); img.alt = '';
            img.className = 'link-icon';
            a.appendChild(img);
            savedLinksContainer.appendChild(a);
        });
    }

    // Ограничивает минимум в 1 поле и прячет кнопку удаления, если одно
    function enforceMinInputs() {
        const items = linkContainer.querySelectorAll('.link-input');
        items.forEach(div => {
            const btn = div.querySelector('.remove-link-btn');
            btn.style.display = items.length > 1 ? '' : 'none';
        });
    }

    // Инициализирует SortableJS
    function setupDragDrop() {
        if (sortableInstance) sortableInstance.destroy();
        sortableInstance = new Sortable(linkContainer, {
            handle: '.drag-handle-link',
            animation: 150,
            onEnd: () => {
                saveState();
                enforceMinInputs();
            }
        });
    }

    // Очищает спиннер
    function hideSpinner() {
        const sp = modalWrapper.querySelector('.loading-spinner');
        if (sp) sp.remove();
    }

    // Настройка кнопок внутри модалки
    function setupButtons() {
        addLinkBtn.addEventListener('click', () => {
            linkContainer.appendChild(createLinkInput());
            enforceMinInputs();
            setupDragDrop();
        });

        saveLinksBtn.addEventListener('click', async () => {
            saveState();
            if (window.linkWidgetState.length === 0) {
                showNotification('Вы не указали ни одной ссылки');
                return;
            }

            modalWrapper.insertAdjacentHTML('beforeend', spinnerHtml);
            try {
                const formData = new FormData();
                formData.append('links', JSON.stringify(window.linkWidgetState));
                formData.append('block_type', 'link');
                await saveBlock(formData, controller.signal);
                location.reload();
            } catch (err) {
                console.error(err);
                showNotification('Ошибка при сохранении ссылок');
            } finally {
                hideSpinner();
            }
        });

        deleteBlockBtn?.addEventListener('click', async () => {
            const id = linksField.dataset.blockId;
            if (!id) return;
            try {
                await deleteBlock(id, controller.signal);
                location.reload();
            } catch (e) {
                console.error(e);
            }
        });
    }

    // Закрытие через утилиты
    registerModalCloseHandlers(modalWrapper, () => {}, controller);

    // Обработчик клика на сам виджет
    container.addEventListener('click', e => {
        const widget = e.target.closest('.widget[data-type="link"]');
        if (!widget) return;

        // Закрыть другую открытую
        const openOne = document.querySelector('.modal-wrapper.active');
        if (openOne) closeModal(openOne);

        // Выставить заголовок
        modalBody.querySelector('h2').textContent = widget.dataset.title || 'Ссылка';
        // Показать или скрыть контент
        if (widget.dataset.id) {
            // При редактировании можно подгрузить прошлые ссылки
            window.linkWidgetState = JSON.parse(widget.dataset.links || '[]');
        } else {
            window.linkWidgetState = [];
        }
        restoreState();
        renderSavedLinks();
        openModal(modalWrapper);
    });

    // Кнопка закрытия
    closeModalBtn.addEventListener('click', () => closeModal(modalWrapper));

    // Первичная инициализация
    setupButtons();
    restoreState();
});



















// document.addEventListener('DOMContentLoaded', () => {
//     const modalWrapper = document.getElementById('modal-link');
//     const modal = modalWrapper.querySelector('.modal');
//     const closeModalButton = document.querySelector('.close-modal-button');
//     const linkWidgets = document.querySelectorAll('.widget[data-type="link"]');
//     const linkWidgetContent = document.getElementById('link-widget-content');
//     const modalBody = document.getElementById('modal-body');
//     const savedLinksContainer = document.querySelector('.saved-links-container');
//     const linkContainer = document.querySelector('.link-input-container');
//     const initialField = document.querySelector('.custom-link-field');
    
//     let sortableInstance = null;

//     // Функция для скрытия спиннера
//     function hideLoadingSpinner() {
//         const spinner = document.querySelector('.loading-spinner');
//         if (spinner) spinner.remove();
//     }

//     // Функция, закрывающая модальное окно
//     function closeModalForWidget() {
//         modalWrapper.classList.remove('visible');
//         setTimeout(() => {
//             if (!document.querySelector('.modal-wrapper.visible')) {
//                 document.body.classList.remove('modal-open');
//                 document.body.style.overflow = 'auto';
//             }
//         }, 100);
//     }
    
//     // Если у начального поля ввода ссылки вводят текст, меняем иконку сразу
//     initialField.addEventListener('input', () => {
//         updateIcon(initialField);
//     });
    
//     // Для каждой «кнопки-виджета» .widget навешиваем открытие модалки
//     linkWidgets.forEach(widget => {
//         widget.addEventListener('click', () => {
//             const widgetTitle = widget.dataset.title;
//             modalWrapper.classList.add('visible');
//             document.body.classList.add('modal-open');
//             document.body.style.overflow = 'hidden';
            
//             const defaultBlock = modalBody.querySelector('.default-content');
//             if (widgetTitle === 'Ссылка') {
//                 modalBody.querySelector('h2').textContent = widgetTitle;
//                 linkWidgetContent.classList.remove('hidden');
//                 modalBody.querySelector('.default-content').classList.add('hidden');
//                 if (defaultBlock) defaultBlock.classList.add('hidden');
//                 restoreLinkWidgetState();
//             } else {
//                 linkWidgetContent.classList.add('hidden');
//                 if (defaultBlock) defaultBlock.classList.remove('hidden');
//             }
//         });
//     });
    
//     // Закрытие модалки по нажатию на крестик
//     closeModalButton.addEventListener('click', closeModalForWidget);
//     modal.addEventListener('click', (e) => { 
//         if (e.target === modal) closeModalForWidget(); 
//     });
    
//     // Настройка функционала при клике на «Добавить ссылку» и «Сохранить ссылки»
//     function setupLinkWidgetFunctionality() {
//         document.getElementById('add-link').addEventListener('click', () => {
//             linkContainer.appendChild(createLinkInput());
//             setupDragAndDrop();
//             enforceMinimumInput();
//         });
        
//         document.getElementById('save-links').addEventListener('click', async () => {
//             saveLinkWidgetState();
            
//             // Клиентская валидация: проверяем, что есть хотя бы одна ссылка
//             if (window.linkWidgetState.length === 0) {
//                 showNotification('Вы не указали ни одной ссылки');
//                 return;
//             }
            
//             const linksJson = JSON.stringify(window.linkWidgetState);
//             try {
//                 const response = await fetch('/mixlink/save_links', {
//                     method: 'POST',
//                     headers: {'Content-Type': 'application/x-www-form-urlencoded'},
//                     body: new URLSearchParams({ links: linksJson })
//                 });
//                 hideLoadingSpinner();
                
//                 if (response.ok) {
//                     location.reload();
//                 } else if (response.status === 400) {
//                     showNotification('Некорректные данные');
//                 } else {
//                     const errorData = await response.json();
//                     showNotification(errorData.detail || 'Не удалось сохранить ссылки');
//                 }
//             } catch (error) {
//                 hideLoadingSpinner();
//                 console.error('Error saving links:', error);
//                 showNotification('Произошла ошибка при сохранении ссылок');
//             }
//         });
//     }
    
//     // Инициализация SortableJS для возможности перетаскивать поля ввода
//     function setupDragAndDrop() {
//         if (sortableInstance) sortableInstance.destroy();
//         sortableInstance = new Sortable(linkContainer, {
//             handle: '.drag-handle-link', // за что захватывать элемент
//             animation: 300, // плавность анимации перетаскивания
//             onEnd: () => { 
//                 saveLinkWidgetState();
//                 enforceMinimumInput();
//             }
//         });
//     }
    
//     // Создаём новый div с полем ввода ссылки
//     function createLinkInput(link = '') {
//         const linkInput = document.createElement('div');
//         linkInput.classList.add('link-input');
//         linkInput.innerHTML = `
//             <span class="drag-handle-link">⋮⋮</span>
//             <input type="text" placeholder="Вставьте ссылку" class="custom-link-field" value="${link}">
//             <img src="" alt="Custom Link Icon" class="custom-link-icon hidden">
//             <button type="button" class="remove-link-btn">✖</button>
//         `;

//         // Навешиваем обновление иконки при вводе
//         const customLinkField = linkInput.querySelector('.custom-link-field');
//         customLinkField.addEventListener('input', () => updateIcon(customLinkField));

//         // 2) Навешиваем обработчик на кнопку «✖» для удаления этого блока
//         const removeBtn = linkInput.querySelector('.remove-link-btn');
//         removeBtn.addEventListener('click', () => {
//             linkInput.remove();
//             saveLinkWidgetState();
//             enforceMinimumInput();
//             renderSavedLinks();
//         });

//         return linkInput;
//     }
    
//     // Обновление иконки рядом с полем ввода, основываясь на URL
//     function updateIcon(inputField) {
//         const customLinkIcon = inputField.nextElementSibling;
//         customLinkIcon.src = getPlatformIcon(inputField.value);
//         customLinkIcon.classList.remove('hidden');
//     }
    
//     // Возвращает путь к иконке, исходя из содержимого URL
//     function getPlatformIcon(url) {
//         const platforms = {
//             youtube: '/mixlink/widgets/images/youtube.png',
//             pinterest: '/mixlink/widgets/images/pinterest.png',
//             // x: '/mixlink/widgets/images/x.png',
//             instagram: '/mixlink/widgets/images/instagram.png',
//             default: '/mixlink/widgets/images/link.png',
//             whatsapp: '/mixlink/widgets/images/whatsapp.png',
//             telegram: '/mixlink/widgets/images/telegram.png',
//             artstation: '/mixlink/widgets/images/artstation.png',
//             behance: '/mixlink/widgets/images/behance.png',
//             facebook: '/mixlink/widgets/images/facebook.png',
//             spotify: '/mixlink/widgets/images/spotify.png',
//             tiktok: '/mixlink/widgets/images/tiktok.png'
//         };
//         for (const key in platforms) {
//             if (url.includes(key)) return platforms[key];
//         }
//         return platforms.default;
//     }
    
//     // Актуальная версия restoreLinkWidgetState: очищаем контейнер и создаём поля на основании window.linkWidgetState
//     function restoreLinkWidgetState() {
//         linkContainer.innerHTML = '';
//         if (!window.linkWidgetState || window.linkWidgetState.length === 0) {
//             const emptyInput = createLinkInput('');
//             linkContainer.appendChild(emptyInput);
//             hideRemoveButton(emptyInput);
//         } else {
//             window.linkWidgetState.forEach(link => {
//                 const linkInput = createLinkInput(link.url);
//                 linkContainer.appendChild(linkInput);
//                 const inputField = linkInput.querySelector('.custom-link-field');
//                 updateIcon(inputField);
//             });
//         }
//         setupDragAndDrop();
//         enforceMinimumInput();
//     }
    
//     // Текущая версия saveLinkWidgetState: пробегаем по каждому .link-input, берём введённый URL и пишем в global state
//     function saveLinkWidgetState() {
//         window.linkWidgetState = [];
//         linkContainer.querySelectorAll('.link-input').forEach((linkInput) => {
//             const inputField = linkInput.querySelector('input');
//             const rawUrl = inputField.value.trim();
//             if (rawUrl !== '') {
//                 let title = rawUrl;
//                 try {
//                     const u = new URL(rawUrl);
//                     title = u.hostname;
//                 } catch (_){}
//                 window.linkWidgetState.push({ title, url: rawUrl });
//             }
//         });
//         document.getElementById('links-field').value = JSON.stringify(window.linkWidgetState);
//     }

//     // Текущая версия renderSavedLinks: для каждого объекта {title, url} создаём <a> с иконкой и текстом
//     function renderSavedLinks() {
//         savedLinksContainer.innerHTML = '';
//         window.linkWidgetState.forEach(link => {
//             const linkElement = document.createElement('a');
//             linkElement.href = link.url;
//             linkElement.target = '_blank';
//             linkElement.classList.add('saved-link');

//             const linkIcon = document.createElement('img');
//             linkIcon.src = link.icon || getPlatformIcon(link.url);
//             linkIcon.alt = 'Link Icon';
//             linkIcon.classList.add('link-icon');

//             linkElement.appendChild(linkIcon);
//             savedLinksContainer.appendChild(linkElement);
//         });
//         updateIconLayout();
//     }
    
//     // Функция, которая выстраивает все сохранённые ссылки в ряды по 8, затем по 7 и так далее
//     function updateIconLayout() {
//         const icons = [...savedLinksContainer.children];
//         const maxPerRow = [8, 7];
//         let currentRowSize = 0;
//         let rowIndex = 0;
        
//         observer.disconnect();
//         savedLinksContainer.innerHTML = '';
//         let rowDiv = document.createElement('div');
//         rowDiv.classList.add('icon-row');
//         savedLinksContainer.appendChild(rowDiv);
        
//         icons.forEach((icon) => {
//             rowDiv.appendChild(icon);
//             currentRowSize++;
            
//             if (currentRowSize >= maxPerRow[rowIndex % 2]) {
//                 rowDiv = document.createElement('div');
//                 rowDiv.classList.add('icon-row');
//                 savedLinksContainer.appendChild(rowDiv);
//                 currentRowSize = 0;
//                 rowIndex++;
//             }
//         });
//         observer.observe(savedLinksContainer, { childList: true });
//     }
    
//     // MutationObserver следит за изменением потомков savedLinksContainer и перестраивает ряды
//     const observer = new MutationObserver(() => {
//         updateIconLayout();
//     });
//     observer.observe(savedLinksContainer, { childList: true });
   
//     // Один раз вызовем updateIconLayout, чтобы выровнять уже существующие элементы (если они были)
//     updateIconLayout();
    
//     // Наконец, инициализируем слушатели для кнопок «Добавить ссылку» и «Сохранить ссылки»
//     setupLinkWidgetFunctionality();

//     // Эти две маленькие утилиты обеспечат:
//     function enforceMinimumInput() {
//         const allInputs = linkContainer.querySelectorAll('.link-input');
//         if (allInputs.length === 1) {
//             hideRemoveButton(allInputs[0]);
//         } else {
//             allInputs.forEach(div => showRemoveButton(div));
//         }
//     }

//     function hideRemoveButton(linkInputDiv) {
//         const btn = linkInputDiv.querySelector('.remove-link-btn');
//         if (btn) btn.style.display = 'none';
//     }
//     function showRemoveButton(linkInputDiv) {
//         const btn = linkInputDiv.querySelector('.remove-link-btn');
//         if (btn) btn.style.display = 'inline-flex';
//     }
// });