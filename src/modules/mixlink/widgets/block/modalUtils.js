export function openModal(modal) {
    if (!(modal instanceof HTMLElement)) {
        console.warn("openModal: передан неверный элемент", modal);
        return;
    }
    modal.classList.add("active");
    document.body.classList.add("modal-open");
}

export function closeModal(modal) {
    if (!(modal instanceof HTMLElement)) {
        console.warn("closeModal: передан неверный элемент", modal);
        return;
    }

    modal.classList.remove("active");
    setTimeout(() => {
        if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
            document.body.classList.remove("modal-open");
            // document.body.style.overflow = "hidden";
            document.body.style.overflow = "auto";
        }
    }, 100);
}

export function registerModalCloseHandlers(modal, resetCallback, controller) {    
    // Закрытие модалки по крестику
    modal.querySelectorAll(".close-modal-button").forEach(btn => {
        btn.addEventListener("click", () => {
            closeModal(modal);
            resetCallback();
            controller.abort();
        });
    });

    // Закрываем модалку при клике вне контента
    modal.addEventListener("click", e => {
        if (e.target === modal) {
            closeModal(modal);
            resetCallback();
            controller.abort();
        }
    });
}
