document.addEventListener('DOMContentLoaded', () => {
    const modal = document.querySelector('#widget-modal');
    const closeModalButton = document.querySelector('.close-modal-button');
    const widgets = document.querySelectorAll('.widget');
    const linkWidgetContent = document.getElementById('link-widget-content');
    const modalBody = document.getElementById('modal-body');
    const savedLinksContainer = document.querySelector('.saved-links-container');
    const linkContainer = document.querySelector('.link-input-container');
    const initialField = document.querySelector('.custom-link-field');
    
    // Храним именно здесь, в глобальной области, чтобы main.html кросс‐скриптом могия взять
    // window.linkWidgetState = [];

    // let linkWidgetState = [];
    let sortableInstance = null;
    
    function closeModalForWidget() {
        modal.classList.remove('visible');
        setTimeout(() => {
            if (!document.querySelector('.modal-wrapper.visible')) {
                document.body.classList.remove('modal-open');
                document.body.style.overflow = 'auto';
            }
        }, 100);
    }
    
    initialField.addEventListener('input', () => {
        updateIcon(initialField);
    });
    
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
                modalBody.innerHTML = `<h2>${widgetTitle}</h2><p>${widget.dataset.content}</p>`;
            }
        });
    });
    
    closeModalButton.addEventListener('click', closeModalForWidget);
    modal.addEventListener('click', (e) => { 
        if (e.target === modal) closeModalForWidget(); 
    });
    
    function setupLinkWidgetFunctionality() {
        document.getElementById('add-link').addEventListener('click', () => {
            linkContainer.appendChild(createLinkInput());
            setupDragAndDrop();
        });
        
        document.getElementById('save-links').addEventListener('click', () => {
            saveLinkWidgetState();
            renderSavedLinks();
        });
    }
    
    function setupDragAndDrop() {
        if (sortableInstance) sortableInstance.destroy();
        
        sortableInstance = new Sortable(linkContainer, {
            handle: '.drag-handle',
            animation: 150,
            onEnd: saveLinkWidgetState
        });
    }
    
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
        
        return linkInput;
    }
    
    function updateIcon(inputField) {
        const customLinkIcon = inputField.nextElementSibling;
        customLinkIcon.src = getPlatformIcon(inputField.value);
        customLinkIcon.classList.remove('hidden');
    }
    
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
    
    // function restoreLinkWidgetState() {
    //     linkContainer.innerHTML = '';
    //     linkWidgetState.forEach(link => {
    //         const linkInput = createLinkInput(link.url);
    //         linkContainer.appendChild(linkInput);
    //     });
    //     setupDragAndDrop();
    // }

    function restoreLinkWidgetState() {
        linkContainer.innerHTML = '';
        window.linkWidgetState.forEach(link => {
            const linkInput = createLinkInput(link.url);
            linkContainer.appendChild(linkInput);
        });
        setupDragAndDrop();
    }
    
    // function saveLinkWidgetState() {
    //     linkWidgetState = [];
    //     linkContainer.querySelectorAll('.link-input').forEach(linkInput => {
    //         const inputField = linkInput.querySelector('input');
    //         const icon = getPlatformIcon(inputField.value);
    //         if (inputField.value.trim() !== '') linkWidgetState.push({ url: inputField.value.trim(), icon });
    //     });
    // }
    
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
    }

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
            linkElement.append(link.title);
            savedLinksContainer.appendChild(linkElement);
        });
        updateIconLayout();
    }
    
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
    
    const observer = new MutationObserver(() => {
        updateIconLayout();
    });
    
    observer.observe(savedLinksContainer, { childList: true });
    updateIconLayout();
    setupLinkWidgetFunctionality();
});
