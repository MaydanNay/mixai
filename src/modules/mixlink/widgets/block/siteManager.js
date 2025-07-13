import { closeModal } from '/mixlink/widgets/block/modalUtils.js';
import { LoadingOverlay } from '/mixlink/widgets/block/overlayLoaders.js';

export async function saveBlock(modal, formData, signal) {
    console.log("Отправка данных:", [...formData.entries()]);

    // Показываем спиннер
    LoadingOverlay.show(modal);

    try {
        const response = await fetch("/mixlink/save_block", {
            method: "POST",
            body: formData,
            signal
        });

        if (!response.ok) {
            const err = await response.json().catch(() => ({ detail: response.statusText }));
            showNotification('Не удалось сохранить блок, попробуйте позже');
            throw new Error(err.detail);
        }

        const { block } = await response.json();
        showNotification('Блок успешно сохранён');
        document.querySelectorAll('.modal-wrapper.active').forEach(m => closeModal(m));
        return block;
    } catch (err) {
        if (err.name === 'AbortError') showNotification('Сохранение было отменено');
        else showNotification('Ошибка сети при сохранении блока');
        throw err;
    } finally {
        LoadingOverlay.hide(modal);
    }
}

export async function deleteBlock(modal, blockId, signal) {
    if (!blockId) return;
    if (!confirm("Вы уверены что хотите удалить блок?")) return;

    // Показываем спиннер
    LoadingOverlay.show(modal);

    try {
        const response = await fetch(`/mixlink/delete_block`, {
            method: "DELETE",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ id: blockId }),
            signal
        });

        if (!response.ok) {
            const err = await response.json().catch(()=>({ detail: response.statusText }));
            showNotification("Не удалось сохранить блок, попробуйте позже");
            throw new Error(err.detail);
        }
    
        showNotification('Блок успешно удалён');
        document.querySelectorAll('.modal-wrapper.active').forEach(m => closeModal(m));
        const el = document.querySelector(`.widget[data-id="${blockId}"]`);
        if (el) el.remove();

        return true;
    } catch (err) {
        if (err.name === 'AbortError') showNotification('Удаление было отменено');
        else showNotification('Ошибка сети при удалении блока');
        throw err;
    } finally {
        LoadingOverlay.hide(modal);
    }
}