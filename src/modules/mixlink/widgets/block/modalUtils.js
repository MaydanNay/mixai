export function openModal(modal) {
    modal.classList.add("active");
    document.body.classList.add("modal-open");
}

export function closeModal(modal) {
    if (!modal) return;
    modal.classList.remove("active");
    setTimeout(() => {
        if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
        document.body.classList.remove("modal-open");
        document.body.style.overflow = "auto";
        }
    }, 100);
}

export function registerModalCloseHandlers(resetCallback, controller) {    
    // Закрытие модалки по крестику
    document.querySelectorAll(".close-modal-button").forEach(btn => {
        btn.addEventListener("click", () => {
            const modal = btn.closest(".modal-wrapper");
            if (modal) {
                closeModal(modal);
                if (typeof resetCallback === "function") resetCallback();
                controller.abort();
            }
        });
    });

    // Закрываем модалку при клике вне контента
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", e => {
            if (e.target === modal) {
                closeModal(modal);
                if (typeof resetCallback === "function") resetCallback();
                controller.abort();
            }
        });
    });
}
