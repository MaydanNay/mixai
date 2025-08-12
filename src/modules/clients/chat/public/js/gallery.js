// === JS: галерея-просмотрщик с навигацией и зумом ===
(function(){
    let currentIndex = 0;
    let mediaItems = [];

    function openImageGallery(startSrc) {
        mediaItems = Array.from(document.querySelectorAll('.message-image, .message-video'))  // Добавлено видео
            .map(el => ({src: el.src, type: el.tagName.toLowerCase()}));
        currentIndex = mediaItems.findIndex(item => item.src === startSrc);
        if (currentIndex < 0) currentIndex = 0;

        const overlay = document.createElement('div');
        overlay.className = 'image-viewer-overlay';
        // <img src="${images[currentIndex]}" alt="Preview" class="image-viewer-img"/>
        overlay.innerHTML = `
            <div class="image-viewer-content">
            <button class="image-viewer-close">&times;</button>
            <button class="image-viewer-prev">&#10094;</button>
            <div class="media-container"></div>
            <button class="image-viewer-next">&#10095;</button>
            </div>
        `;
        document.body.appendChild(overlay);
    
        const container = overlay.querySelector('.media-container');
        const closeBtn = overlay.querySelector('.image-viewer-close');
        const prevBtn = overlay.querySelector('.image-viewer-prev');
        const nextBtn = overlay.querySelector('.image-viewer-next');
    
        function updateMedia() {
            container.innerHTML = '';
            const item = mediaItems[currentIndex];
            let el;
            if (item.type === 'img') {
                el = document.createElement('img');
                el.src = item.src;
                el.className = 'image-viewer-img';
            } else if (item.type === 'video') {
                el = document.createElement('video');
                el.src = item.src;
                el.controls = true;
                el.className = 'image-viewer-video';
            }
            container.appendChild(el);
        }
        updateMedia();

        // Навигация
        prevBtn.onclick = (e) => {
            e.stopPropagation();
            currentIndex = (currentIndex - 1 + mediaItems.length) % mediaItems.length;
            updateMedia();
        };
        nextBtn.onclick = (e) => {
            e.stopPropagation();
            currentIndex = (currentIndex + 1) % mediaItems.length;
            updateMedia();
        };
    
        // Зум по клику (только для img)
        container.onclick = (e) => {
            e.stopPropagation();
            if (e.target.tagName === 'IMG') e.target.classList.toggle('zoomed');
        };
    
        // Закрытие
        overlay.onclick = (e) => {
            if (e.target === overlay || e.target === closeBtn) {
                document.body.removeChild(overlay);
            }
        };
    }
  
    // Делегируем клик по картинке
    document.getElementById('chat-messages').addEventListener('click', e => {
        if (e.target.classList.contains('message-image') || e.target.tagName === 'VIDEO') {
            openImageGallery(e.target.src);
        }
    });
})();
