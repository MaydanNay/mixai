/**
 * Делает элемент draggable по backgroundPosition.
 *
 * @param {HTMLElement} element — элемент, у которого двигаем background-position
 * @param {HTMLInputElement} posInput — скрытое поле, куда сохраняем финальную позицию
 */
export function makeBackgroundDraggable(element, posInput) {
    // Базовая инициализация
    element.style.cursor = 'grab';
    element.style.touchAction = 'none';
    element.style.userSelect  = 'none';
    if (!element.style.backgroundPosition) {
        element.style.backgroundPosition = '0px 0px';
    }

    let isDragging = false, startX = 0, startY = 0, initX = 0, initY = 0;

    function onDown(e) {
        if (!element.style.backgroundImage) return;

        isDragging = true;
        startX = e.clientX;
        startY = e.clientY;

        const [sx, sy] = element.style.backgroundPosition.split(' ').map(v => parseInt(v, 10));
        initX = isNaN(sx) ? 0 : sx;
        initY = isNaN(sy) ? 0 : sy;

        element.style.cursor = 'grabbing';
        element.setPointerCapture(e.pointerId);
        e.preventDefault();
    }

    function onMove(e) {
        if (!isDragging) return;
        let x = initX + (e.clientX - startX);
        let y = initY + (e.clientY - startY);

        const minX = +element.dataset.minX || 0;
        const minY = +element.dataset.minY || 0;
        x = Math.max(minX, Math.min(0, x));
        y = Math.max(minY, Math.min(0, y));

        element.style.backgroundPosition = `${x}px ${y}px`;
        e.preventDefault();
    }

    function onUp(e) {
        if (isDragging) {
            element.releasePointerCapture(e.pointerId);
            posInput.value = element.style.backgroundPosition;
        }
        isDragging = false;
        element.style.cursor = 'grab';
        e.preventDefault();
    }

    // Сброс при прерывании жеста
    function onCancel(e) {
        onUp(e);
    }

    // Если уйдёт мышь/палец за пределы
    function onLeave() {
        if (!isDragging) element.style.cursor = 'grab';
    }

    element.addEventListener('pointerdown', onDown);
    element.addEventListener('pointermove', onMove);
    element.addEventListener('pointerup', onUp);
    element.addEventListener('pointercancel', onCancel);
    element.addEventListener('pointerleave', onLeave);
}
