// document.addEventListener('DOMContentLoaded', () => {
//     const modal = document.querySelector('#widget-modal');
//     const closeModalButton = document.querySelector('.close-modal-button');
//     const widgets = document.querySelectorAll('.widget');
//     const linkWidgetContent = document.getElementById('link-widget-content');
//     const modalBody = document.getElementById('modal-body');
//     const savedLinksContainer = document.querySelector('.saved-links-container');
//     const linkContainer = document.querySelector('.link-input-container');
//     const initialField = document.querySelector('.custom-link-field');
    
//     let sortableInstance = null;

//     // Функция, закрывающая модальное окно
//     function closeModalForWidget() {
//         modal.classList.remove('visible');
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
//     widgets.forEach(widget => {
//         widget.addEventListener('click', () => {
//             const widgetTitle = widget.dataset.title;
//             modal.classList.add('visible');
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
//                 if (defaultBlock) {
//                     defaultBlock.classList.remove('hidden');
//                 }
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
        
//         document.getElementById('save-links').addEventListener('click', () => {
//             saveLinkWidgetState();
//             renderSavedLinks();
//         });
//     }
    
//     // Инициализация SortableJS для возможности перетаскивать поля ввода
//     function setupDragAndDrop() {
//         if (sortableInstance) sortableInstance.destroy();
//         sortableInstance = new Sortable(linkContainer, {
//             handle: '.drag-handle', // за что захватывать элемент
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
//             <span class="drag-handle">⋮⋮</span>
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
//             x: '/mixlink/widgets/images/x.png',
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











document.addEventListener('DOMContentLoaded', () => {
    const modal = document.querySelector('#widget-modal');
    const closeModalButton = document.querySelector('.close-modal-button');
    const widgets = document.querySelectorAll('.widget');
    const linkWidgetContent = document.getElementById('link-widget-content');
    const modalBody = document.getElementById('modal-body');
    const savedLinksContainer = document.querySelector('.saved-links-container');
    const linkContainer = document.querySelector('.link-input-container');
    const hiddenLinksField = document.getElementById('links-field');
    let sortableInstance = null;

    // Закрытие модалки
    function closeModalForWidget() {
        modal.classList.remove('visible');
        setTimeout(() => {
            if (!document.querySelector('.modal-wrapper.visible')) {
                document.body.classList.remove('modal-open');
                document.body.style.overflow = 'auto';
            }
        }, 100);
    }

    // Открытие модалки при клике на .widget
    widgets.forEach(widget => {
        widget.addEventListener('click', () => {
            const widgetTitle = widget.dataset.title;
            modal.classList.add('visible');
            document.body.classList.add('modal-open');
            document.body.style.overflow = 'hidden';

            if (widgetTitle === 'Ссылка') {
                modalBody.querySelector('h2').textContent = widgetTitle;
                linkWidgetContent.classList.remove('hidden');
                modalBody.querySelector('.default-content').classList.add('hidden');
                restoreLinkWidgetState();
            } else {
                linkWidgetContent.classList.add('hidden');
                modalBody.querySelector('.default-content').classList.remove('hidden');
            }
        });
    });

    closeModalButton.addEventListener('click', closeModalForWidget);
    modal.addEventListener('click', e => {
        if (e.target === modal) closeModalForWidget();
    });

    // Создать новый инпут для ссылки
    function createLinkInput(link = '') {
        const div = document.createElement('div');
        div.classList.add('link-input');
        div.innerHTML = `
            <span class="drag-handle">⋮⋮</span>
            <input type="text" class="custom-link-field" placeholder="Вставьте ссылку" value="${link}">
            <img src="" alt="icon" class="custom-link-icon hidden">
            <button type="button" class="remove-link-btn">✖</button>
        `;

        const input = div.querySelector('.custom-link-field');
        const icon = div.querySelector('.custom-link-icon');
        const removeBtn = div.querySelector('.remove-link-btn');

        input.addEventListener('input', () => {
            icon.src = getPlatformIcon(input.value);
            icon.classList.remove('hidden');
        });

        removeBtn.addEventListener('click', () => {
            div.remove();
            saveLinkWidgetState();
            enforceMinimumInput();
            renderSavedLinks();
        });

        return div;
    }

    // Иконки по URL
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

    // Восстановление состояния из window.linkWidgetState
    function restoreLinkWidgetState() {
        linkContainer.innerHTML = '';
        const list = Array.isArray(window.linkWidgetState) ? window.linkWidgetState : [];
        if (list.length === 0) {
            const first = createLinkInput();
            linkContainer.append(first);
            hideRemoveButton(first);
        } else {
            list.forEach(item => {
                const inp = createLinkInput(item.url);
                linkContainer.append(inp);
                inp.querySelector('.custom-link-field').dispatchEvent(new Event('input'));
            });
        }
        setupDragAndDrop();
        enforceMinimumInput();
    }

    // Сохранение состояний в window и в hidden-поле
    function saveLinkWidgetState() {
        const arr = [];
        linkContainer.querySelectorAll('.link-input').forEach(div => {
            const url = div.querySelector('input').value.trim();
            if (url) {
                let title;
                try {
                    title = new URL(url).hostname;
                } catch {
                    title = url;
                }
                arr.push({ title, url });
            }
        });
        window.linkWidgetState = arr;
        hiddenLinksField.value = JSON.stringify(arr);
    }

    // Рендер сохранённых ссылок под формой
    function renderSavedLinks() {
        savedLinksContainer.innerHTML = '';
        (window.linkWidgetState || []).forEach(link => {
            const a = document.createElement('a');
            a.href = link.url;
            a.target = '_blank';
            a.classList.add('saved-link');
            const img = document.createElement('img');
            img.src = getPlatformIcon(link.url);
            img.alt = '';
            img.classList.add('link-icon');
            a.append(img);
            savedLinksContainer.append(a);
        });
        updateIconLayout();
    }

    // Раскладка иконок по рядам
    function updateIconLayout() {
        const icons = Array.from(savedLinksContainer.children);
        const pattern = [8, 7];
        let idx = 0, count = 0;
        savedLinksContainer.innerHTML = '';
        let row = document.createElement('div');
        row.classList.add('icon-row');
        savedLinksContainer.append(row);
        icons.forEach(icon => {
            row.append(icon);
            count++;
            if (count >= pattern[idx % 2]) {
                idx++; count = 0;
                row = document.createElement('div');
                row.classList.add('icon-row');
                savedLinksContainer.append(row);
            }
        });
    }

    // Drag & drop
    function setupDragAndDrop() {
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

    // Удаление кнопки удаления, если всего один инпут
    function enforceMinimumInput() {
        const inputs = linkContainer.querySelectorAll('.link-input');
        if (inputs.length === 1) {
            hideRemoveButton(inputs[0]);
        } else {
            inputs.forEach(div => showRemoveButton(div));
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

    // Сброс-инициализация
    enforceMinimumInput();
    setupDragAndDrop();
    renderSavedLinks();

    // Кнопка «Добавить ссылку»
    document.getElementById('add-link').addEventListener('click', () => {
        linkContainer.append(createLinkInput());
        setupDragAndDrop();
        enforceMinimumInput();
    });

    // Кнопка «Сохранить».
    document.getElementById('save-links').addEventListener('click', async () => {
        saveLinkWidgetState();
        const formData = new FormData();
        formData.append('links', hiddenLinksField.value);
        try {
            const res = await fetch('/mixlink/save_links', {
                method: 'POST',
                body: formData
            });
            if (res.ok) {
                closeModalForWidget();
                location.reload();
            } else {
                console.error('Ошибка при сохранении ссылок');
            }
        } catch (err) {
            console.error('Ошибка запроса:', err);
        }
    });
});
