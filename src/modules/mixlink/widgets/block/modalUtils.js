export function openModal(modal) {
    if (!(modal instanceof HTMLElement)) {
        console.warn("openModal: передан неверный элемент", modal);
        return;
    }
    console.log('Открытие модалки:', modal.id);
    modal.style.display = 'flex';
    modal.classList.add("active");
    document.body.classList.add("modal-open");
    document.body.style.overflow = "hidden";
    console.log('Модалка имеет класс active:', modal.classList.contains('active'));
    console.log('Стиль display модалки:', window.getComputedStyle(modal).display);
}

export function closeModal(modal) {
    if (!(modal instanceof HTMLElement)) {
        console.warn("closeModal: передан неверный элемент", modal);
        return;
    }
    modal.classList.remove("active");
    setTimeout(() => {
        modal.style.display = "none";

        if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}

export function registerModalCloseHandlers(modal, resetCallback, controller) {    
    modal.querySelectorAll(".close-modal-button").forEach(btn => {
        btn.addEventListener("click", () => {
            closeModal(modal);
            resetCallback();
            controller.abort();
        });
    });

    modal.addEventListener("click", e => {
        if (e.target === modal) {
            closeModal(modal);
            resetCallback();
            controller.abort();
        }
    });
}
