document.addEventListener('DOMContentLoaded', () => {
    // Получаем нужные DOM-элементы и сохраняем их в константы
    const modal = document.querySelector('#widget-modal');
    const closeModalButton = document.querySelector('.close-modal-button');
    const widgets = document.querySelectorAll('.widget');
    const linkWidgetContent = document.getElementById('link-widget-content');
    const modalBody = document.getElementById('modal-body');
    const savedLinksContainer = document.querySelector('.saved-links-container');
    const linkContainer = document.querySelector('.link-input-container');
    const initialField = document.querySelector('.custom-link-field');
    
    // Храним состояние списка ссылок глобально, чтобы к нему мог обращаться и main.html, и остальные функции
    // window.linkWidgetState = [];

    let sortableInstance = null;
    // — здесь будет инстанс SortableJS (для перетаскивания полей ввода), пока не инициализирован.

    // Функция, закрывающая модальное окно
    function closeModalForWidget() {
        modal.classList.remove('visible');
        setTimeout(() => {
            // как только остальные модалки не видны, снимаем блокировку скролла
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
            const widgetTitle = widget.dataset.title; // название виджета (например, «Ссылка»)
            modal.classList.add('visible');
            document.body.classList.add('modal-open');
            document.body.style.overflow = 'hidden';
            
            if (widgetTitle === 'Ссылка') {
                // если пользователь кликнул именно по виджету «Ссылка»:
                modalBody.querySelector('h2').textContent = widgetTitle;
                linkWidgetContent.classList.remove('hidden');
                modalBody.querySelector('.default-content').classList.add('hidden');
                restoreLinkWidgetState();
            } else {
                // для остальных виджетов (например, «Блок», «AI-сотрудник»):
                linkWidgetContent.classList.add('hidden');
                modalBody.innerHTML = `<h2>${widgetTitle}</h2><p>${widget.dataset.content}</p>`;
            }
        });
    });
    
    // Закрытие модалки по нажатию на крестик
    closeModalButton.addEventListener('click', closeModalForWidget);
    
    // Если кликнули за пределами окна (по фону modal), тоже закрываем
    modal.addEventListener('click', (e) => { 
        if (e.target === modal) closeModalForWidget(); 
    });
    
    // Настройка функционала при клике на «Добавить ссылку» и «Сохранить ссылки»
    function setupLinkWidgetFunctionality() {
        document.getElementById('add-link').addEventListener('click', () => {
            // при нажатии «Добавить ссылку» создаём новое поле ввода и добавляем в контейнер
            linkContainer.appendChild(createLinkInput());
            setupDragAndDrop();
        });
        
        document.getElementById('save-links').addEventListener('click', () => {
            // при нажатии «Сохранить» формируем window.linkWidgetState и сразу отрисовываем внизу
            saveLinkWidgetState();
            renderSavedLinks();
        });
    }
    
    // Инициализация SortableJS для возможности перетаскивать поля ввода
    function setupDragAndDrop() {
        if (sortableInstance) sortableInstance.destroy();
        
        sortableInstance = new Sortable(linkContainer, {
            handle: '.drag-handle', // за что захватывать элемент
            animation: 150, // плавность анимации перетаскивания
            onEnd: saveLinkWidgetState // после каждого перетаскивания обновляем state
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
        `;

        const customLinkField = linkInput.querySelector('.custom-link-field');
        customLinkField.addEventListener('input', () => updateIcon(customLinkField));
        // — при вводе в новое поле сразу обновляем иконку

        return linkInput;
    }
    
    // Обновление иконки рядом с полем ввода, основываясь на URL
    function updateIcon(inputField) {
        const customLinkIcon = inputField.nextElementSibling; // <img> после <input>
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
        window.linkWidgetState.forEach(link => {
            const linkInput = createLinkInput(link.url);
            linkContainer.appendChild(linkInput);
        });
        setupDragAndDrop();
        console.log('Restoring links:', window.linkWidgetState);
    }
    
    // Закомментированная версия saveLinkWidgetState (устаревшая)

    // function saveLinkWidgetState() {
    //     linkWidgetState = [];
    //     linkContainer.querySelectorAll('.link-input').forEach(linkInput => {
    //         const inputField = linkInput.querySelector('input');
    //         const icon = getPlatformIcon(inputField.value);
    //         if (inputField.value.trim() !== '') linkWidgetState.push({ url: inputField.value.trim(), icon });
    //     });
    // }

    // — в этой версии «сохранялся» только url и icon в локальную переменную linkWidgetState.
    //   Но мы отказались от локальной переменной и перешли на window.linkWidgetState.

    // Текущая версия saveLinkWidgetState: пробегаем по каждому .link-input, берём введённый URL и пишем в global state
    function saveLinkWidgetState() {
        window.linkWidgetState = [];
        linkContainer.querySelectorAll('.link-input').forEach((linkInput, idx) => {
            const inputField = linkInput.querySelector('input');
            const rawUrl = inputField.value.trim();
            if (rawUrl !== '') {
                // Определяем заголовок страницы (просто вытаскиваем, например, домен)
                let title = rawUrl;
                try {
                    const u = new URL(rawUrl);
                    title = u.hostname;
                } catch (_){}
                window.linkWidgetState.push({ title, url: rawUrl });
            }
        });
        // Обновляем скрытое поле в форме
        document.getElementById('links-field').value = JSON.stringify(window.linkWidgetState);
    }

    // Закомментированная версия renderSavedLinks (как было раньше)
    // function renderSavedLinks() {
    //     savedLinksContainer.innerHTML = '';
    //     linkWidgetState.forEach(link => {
    //         const linkElement = document.createElement('a');
    //         linkElement.href = link.url;
    //         linkElement.target = '_blank';
    //         linkElement.classList.add('saved-link');
            
    //         const linkIcon = document.createElement('img');
    //         linkIcon.src = link.icon;
    //         linkIcon.alt = 'Link Icon';
    //         linkIcon.classList.add('link-icon');
            
    //         linkElement.appendChild(linkIcon);
    //         savedLinksContainer.appendChild(linkElement);
    //     });
    //     updateIconLayout();
    // }

    // — в старой версии иконка бралась из поля link.icon (которое у нас теперь не заполняется), 
    //   и не было подписи (текста) рядом с иконкой. Поэтому от неё отказались.

    // Текущая версия renderSavedLinks: для каждого объекта {title, url} создаём <a> с иконкой и текстом
    function renderSavedLinks() {
        savedLinksContainer.innerHTML = '';
        window.linkWidgetState.forEach(link => {
            const linkElement = document.createElement('a');
            linkElement.href = link.url;
            linkElement.target = '_blank';
            linkElement.classList.add('saved-link');

            const linkIcon = document.createElement('img');
            // если где-то в объекте есть поле icon, используем его, иначе берём по URL
            linkIcon.src = link.icon || getPlatformIcon(link.url);
            linkIcon.alt = 'Link Icon';
            linkIcon.classList.add('link-icon');

            linkElement.appendChild(linkIcon);
            linkElement.append(link.title); // добавляем текст (title) после иконки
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
    
    // MutationObserver следит за изменением потомков savedLinksContainer 
    //    и каждый раз вызывает updateIconLayout, чтобы перестроить ряды
    const observer = new MutationObserver(() => {
        updateIconLayout();
    });
    
    observer.observe(savedLinksContainer, { childList: true });
   
    // Один раз вызовем updateIconLayout, чтобы выровнять уже существующие элементы (если они были)
    updateIconLayout();
    
    // Наконец, инициализируем слушатели для кнопок «Добавить ссылку» и «Сохранить ссылки»
    setupLinkWidgetFunctionality();
});
