import { closeModal } from '/mixlink/widgets/block/modalUtils.js';

export async function saveBlock(formData, signal) {
    console.log("Отправка данных:", [...formData.entries()]);
    const response = await fetch("/mixlink/save_block", {
        method: "POST",
        body: formData,
        signal
    });

    if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: response.statusText }));
        showNotification('Не удалось сохранить блок, попробуйте позже');
        throw new Error(err.detail || 'Не удалось сохранить блок');
    }

    const result = await response.json();
    showNotification('Блок успешно сохранён');

    // Закрываем все открытые модалки
    document.querySelectorAll('.modal-wrapper.active').forEach(m => closeModal(m));
    
    // Если сервер вернул ссылку на обновлённую страницу – делаем редирект
    if (result.url) {
        setTimeout(() => window.location.href = result.url, 500);
    } else {
        setTimeout(() => window.location.reload(), 500);
    }
}

export async function deleteBlock(blockId, signal) {
    if (!blockId) return;
    if (!confirm("Вы уверены что хотите удалить блок?")) return;

    const response = await fetch(`/mixlink/delete_block`, {
        method: "DELETE",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ id: blockId }),
        signal
    });
    
    if (!response.ok) {
        const err = await response.json().catch(()=>({ detail: response.statusText }));
        console.error("Ошибка сервера:", err);
        showNotification("Ошибка при удалении блока ");
        throw new Error(err.detail || 'Не удалось удалить блок, попробуйте позже');
    }
    showNotification('Блок успешно удалён');

    // Закрываем модалку
    document.querySelectorAll('.modal-wrapper.active').forEach(m => closeModal(m));

    // Удаляем элемент из DOM
    const el = document.querySelector(`.widget[data-id="${blockId}"]`);
    if (el) el.remove();

    return true;
}