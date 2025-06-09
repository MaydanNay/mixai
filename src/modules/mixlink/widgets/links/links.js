document.addEventListener('DOMContentLoaded', () => {
    const modal = document.querySelector('#widget-modal');
    const closeModalButton = document.querySelector('.close-modal-button');
    const widgets = document.querySelectorAll('.widget');
    const linkWidgetContent = document.getElementById('link-widget-content');
    const modalBody = document.getElementById('modal-body');
    const savedLinksContainer = document.querySelector('.saved-links-container');
    const linkContainer = document.querySelector('.link-input-container');
    const initialField = document.querySelector('.custom-link-field');
    
    let sortableInstance = null;

    // Функция, закрывающая модальное окно
    function closeModalForWidget() {
        modal.classList.remove('visible');
        setTimeout(() => {
            if (!document.querySelector('.modal-wrapper.visible')) {
                document.body.classList.remove('modal-open');
                document.body.style.overflow = 'auto';
            }
        }, 100);
    }
    
    // Если у начального поля ввода ссылки вводят текст, меняем иконку сразу
    initialField.addEventListener('input', () => {
        updateIcon(initialField);
    });
    
    // Для каждой «кнопки-виджета» .widget навешиваем открытие модалки
    widgets.forEach(widget => {
        widget.addEventListener('click', () => {
            const widgetTitle = widget.dataset.title;
            modal.classList.add('visible');
            document.body.classList.add('modal-open');
            document.body.style.overflow = 'hidden';
            
            const defaultBlock = modalBody.querySelector('.default-content');
            if (widgetTitle === 'Ссылка') {
                modalBody.querySelector('h2').textContent = widgetTitle;
                linkWidgetContent.classList.remove('hidden');
                modalBody.querySelector('.default-content').classList.add('hidden');
                if (defaultBlock) defaultBlock.classList.add('hidden');
                restoreLinkWidgetState();
            } else {
                linkWidgetContent.classList.add('hidden');
                if (defaultBlock) {
                    defaultBlock.classList.remove('hidden');
                }
            }
        });
    });
    
    // Закрытие модалки по нажатию на крестик
    closeModalButton.addEventListener('click', closeModalForWidget);
    modal.addEventListener('click', (e) => { 
        if (e.target === modal) closeModalForWidget(); 
    });
    
    // Настройка функционала при клике на «Добавить ссылку» и «Сохранить ссылки»
    // function setupLinkWidgetFunctionality() {
    //     document.getElementById('add-link').addEventListener('click', () => {
    //         linkContainer.appendChild(createLinkInput());
    //         setupDragAndDrop();
    //         enforceMinimumInput();
    //     });
        
    //     document.getElementById('save-links').addEventListener('click', async () => {
    //         saveLinkWidgetState();
    //         const linksJson = JSON.stringify(window.linkWidgetState);
    //         try {
    //             const response = await fetch('/mixlink/save_links', {
    //                 method: 'POST',
    //                 headers: {'Content-Type': 'application/x-www-form-urlencoded'},
    //                 body: new URLSearchParams({ links: linksJson })
    //             });
    //             if (response.ok) {
    //                 renderSavedLinks();
    //             } else {
    //                 showNotification('Не удалось сохранить ссылки');
    //                 console.error('Failed to save links');
    //             }
    //         } catch (error) {
    //             console.error('Error saving links:', error);
    //         }
    //     });
    // }

    function setupLinkWidgetFunctionality() {
        document.getElementById('add-link').addEventListener('click', () => {
            linkContainer.appendChild(createLinkInput());
            setupDragAndDrop();
            enforceMinimumInput();
        });
        
        document.getElementById('save-links').addEventListener('click', async () => {
            saveLinkWidgetState();
            
            // Клиентская валидация: проверяем, что есть хотя бы одна ссылка
            if (window.linkWidgetState.length === 0) {
                showNotification('Вы не указали ни одной ссылки');
                return;
            }
            
            const linksJson = JSON.stringify(window.linkWidgetState);
            try {
                const response = await fetch('/mixlink/save_links', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                    body: new URLSearchParams({ links: linksJson })
                });
                
                if (response.ok) {
                    renderSavedLinks();
                } else {
                    // Получаем текст ошибки от сервера
                    const errorData = await response.json();
                    showNotification(errorData.detail || 'Не удалось сохранить ссылки');
                }
            } catch (error) {
                console.error('Error saving links:', error);
                showNotification('Произошла ошибка при сохранении ссылок');
            }
        });
    }
    
    // Инициализация SortableJS для возможности перетаскивать поля ввода
    function setupDragAndDrop() {
        if (sortableInstance) sortableInstance.destroy();
        sortableInstance = new Sortable(linkContainer, {
            handle: '.drag-handle', // за что захватывать элемент
            animation: 300, // плавность анимации перетаскивания
            onEnd: () => { 
                saveLinkWidgetState();
                enforceMinimumInput();
            }
        });
    }
    
    // Создаём новый div с полем ввода ссылки
    function createLinkInput(link = '') {
        const linkInput = document.createElement('div');
        linkInput.classList.add('link-input');
        linkInput.innerHTML = `
            <span class="drag-handle">⋮⋮</span>
            <input type="text" placeholder="Вставьте ссылку" class="custom-link-field" value="${link}">
            <img src="" alt="Custom Link Icon" class="custom-link-icon hidden">
            <button type="button" class="remove-link-btn">✖</button>
        `;

        // Навешиваем обновление иконки при вводе
        const customLinkField = linkInput.querySelector('.custom-link-field');
        customLinkField.addEventListener('input', () => updateIcon(customLinkField));

        // 2) Навешиваем обработчик на кнопку «✖» для удаления этого блока
        const removeBtn = linkInput.querySelector('.remove-link-btn');
        removeBtn.addEventListener('click', () => {
            linkInput.remove();
            saveLinkWidgetState();
            enforceMinimumInput();
            renderSavedLinks();
        });

        return linkInput;
    }
    
    // Обновление иконки рядом с полем ввода, основываясь на URL
    function updateIcon(inputField) {
        const customLinkIcon = inputField.nextElementSibling;
        customLinkIcon.src = getPlatformIcon(inputField.value);
        customLinkIcon.classList.remove('hidden');
    }
    
    // Возвращает путь к иконке, исходя из содержимого URL
    function getPlatformIcon(url) {
        const platforms = {
            youtube: '/mixlink/widgets/images/youtube.png',
            pinterest: '/mixlink/widgets/images/pinterest.png',
            x: '/mixlink/widgets/images/x.png',
            instagram: '/mixlink/widgets/images/instagram.png',
            default: '/mixlink/widgets/images/link.png',
            whatsapp: '/mixlink/widgets/images/whatsapp.png',
            telegram: '/mixlink/widgets/images/telegram.png',
            artstation: '/mixlink/widgets/images/artstation.png',
            behance: '/mixlink/widgets/images/behance.png',
            facebook: '/mixlink/widgets/images/facebook.png',
            spotify: '/mixlink/widgets/images/spotify.png',
            tiktok: '/mixlink/widgets/images/tiktok.png'
        };
        for (const key in platforms) {
            if (url.includes(key)) return platforms[key];
        }
        return platforms.default;
    }
    
    // Актуальная версия restoreLinkWidgetState: очищаем контейнер и создаём поля на основании window.linkWidgetState
    function restoreLinkWidgetState() {
        linkContainer.innerHTML = '';
        if (!window.linkWidgetState || window.linkWidgetState.length === 0) {
            const emptyInput = createLinkInput('');
            linkContainer.appendChild(emptyInput);
            hideRemoveButton(emptyInput);
        } else {
            window.linkWidgetState.forEach(link => {
                const linkInput = createLinkInput(link.url);
                linkContainer.appendChild(linkInput);
                const inputField = linkInput.querySelector('.custom-link-field');
                updateIcon(inputField);
            });
        }
        setupDragAndDrop();
        enforceMinimumInput();
    }
    
    // Текущая версия saveLinkWidgetState: пробегаем по каждому .link-input, берём введённый URL и пишем в global state
    function saveLinkWidgetState() {
        window.linkWidgetState = [];
        linkContainer.querySelectorAll('.link-input').forEach((linkInput) => {
            const inputField = linkInput.querySelector('input');
            const rawUrl = inputField.value.trim();
            if (rawUrl !== '') {
                let title = rawUrl;
                try {
                    const u = new URL(rawUrl);
                    title = u.hostname;
                } catch (_){}
                window.linkWidgetState.push({ title, url: rawUrl });
            }
        });
        document.getElementById('links-field').value = JSON.stringify(window.linkWidgetState);
    }

    // Текущая версия renderSavedLinks: для каждого объекта {title, url} создаём <a> с иконкой и текстом
    function renderSavedLinks() {
        savedLinksContainer.innerHTML = '';
        window.linkWidgetState.forEach(link => {
            const linkElement = document.createElement('a');
            linkElement.href = link.url;
            linkElement.target = '_blank';
            linkElement.classList.add('saved-link');

            const linkIcon = document.createElement('img');
            linkIcon.src = link.icon || getPlatformIcon(link.url);
            linkIcon.alt = 'Link Icon';
            linkIcon.classList.add('link-icon');

            linkElement.appendChild(linkIcon);
            savedLinksContainer.appendChild(linkElement);
        });
        updateIconLayout();
    }
    
    // Функция, которая выстраивает все сохранённые ссылки в ряды по 8, затем по 7 и так далее
    function updateIconLayout() {
        const icons = [...savedLinksContainer.children];
        const maxPerRow = [8, 7];
        let currentRowSize = 0;
        let rowIndex = 0;
        
        observer.disconnect();
        savedLinksContainer.innerHTML = '';
        let rowDiv = document.createElement('div');
        rowDiv.classList.add('icon-row');
        savedLinksContainer.appendChild(rowDiv);
        
        icons.forEach((icon) => {
            rowDiv.appendChild(icon);
            currentRowSize++;
            
            if (currentRowSize >= maxPerRow[rowIndex % 2]) {
                rowDiv = document.createElement('div');
                rowDiv.classList.add('icon-row');
                savedLinksContainer.appendChild(rowDiv);
                currentRowSize = 0;
                rowIndex++;
            }
        });
        observer.observe(savedLinksContainer, { childList: true });
    }
    
    // MutationObserver следит за изменением потомков savedLinksContainer и перестраивает ряды
    const observer = new MutationObserver(() => {
        updateIconLayout();
    });
    observer.observe(savedLinksContainer, { childList: true });
   
    // Один раз вызовем updateIconLayout, чтобы выровнять уже существующие элементы (если они были)
    updateIconLayout();
    
    // Наконец, инициализируем слушатели для кнопок «Добавить ссылку» и «Сохранить ссылки»
    setupLinkWidgetFunctionality();

    // Эти две маленькие утилиты обеспечат:
    function enforceMinimumInput() {
        const allInputs = linkContainer.querySelectorAll('.link-input');
        if (allInputs.length === 1) {
            hideRemoveButton(allInputs[0]);
        } else {
            allInputs.forEach(div => showRemoveButton(div));
        }
    }

    function hideRemoveButton(linkInputDiv) {
        const btn = linkInputDiv.querySelector('.remove-link-btn');
        if (btn) btn.style.display = 'none';
    }
    function showRemoveButton(linkInputDiv) {
        const btn = linkInputDiv.querySelector('.remove-link-btn');
        if (btn) btn.style.display = 'inline-flex';
    }
});