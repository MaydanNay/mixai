import { modal as imageModal, resetBlockForm, populateImageForm } from '/mixlink/widgets/block/images.js';

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('.widget-container');

    // Открытие модалки
    container.addEventListener("click", e => {
        const widget = e.target.closest('.widget');
        if (!widget) return;

        switch (widget.dataset.type) {
            case 'image':
                widget.dataset.id ? populateImageForm(widget) : resetBlockForm();
                openModal(imageModal);
                break;

            case 'text':
                widget.dataset.id ? populateTextForm(widget) : resetTextForm();
                openModal(textModal);
                break;

            case 'youtube':
                widget.dataset.id ? populateYouTubeForm(widget) : resetYouTubeForm();
                openModal(youtubeModal);
                break;
        }
    });
});
