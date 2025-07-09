function openModal(modal) {
    modal.classList.add("active");
    document.body.classList.add("modal-open");
}

function closeModal(modal) {
    if (!modal) return; 
    modal.classList.remove("active");
    setTimeout(() => {
        if (!document.querySelector(".modal-wrapper.active")) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}