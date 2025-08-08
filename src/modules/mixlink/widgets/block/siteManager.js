import { closeModal } from '/mixlink/widgets/block/modalUtils.js';

export async function saveBlock(modal, formData, signal) {
    console.log("Отправка данных:", [...formData.entries()]);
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
    if (!confirm("Удалить этот блок?")) return;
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



export async function saveGallery(modal, formData, signal, onProgress) {
    LoadingOverlay.show(modal);
    try {
        return await new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open("POST", "/mixlink/save_gallery", true);
            xhr.responseType = "json";

            // attach abort from signal
            if (signal && typeof signal.addEventListener === 'function') {
                if (signal.aborted) {
                    xhr.abort();
                    return reject(new Error('Abort'));
                }
                const onAbort = () => {
                    try { xhr.abort(); } catch (e) {}
                    reject(new Error('Abort'));
                };
                signal.addEventListener('abort', onAbort, { once: true });
            }

            xhr.upload.addEventListener("progress", e => {
                if (e.lengthComputable && typeof onProgress === 'function') {
                    onProgress(e.loaded, e.total);
                }
            });

            xhr.onload = () => {
                LoadingOverlay.hide(modal);
                if (xhr.status >= 200 && xhr.status < 300) {
                    const data = xhr.response;
                    if (!data || !data.block) {
                        showNotification('Неожиданный ответ от сервера');
                        return reject(new Error('Invalid response'));
                    }
                    showNotification('Галерея успешно сохранена');
                    document.querySelectorAll('.modal-wrapper.active').forEach(m => closeModal(m));
                    resolve(data.block);
                } else {
                    const err = xhr.response && xhr.response.detail ? xhr.response.detail : xhr.statusText;
                    showNotification('Не удалось сохранить галерею, попробуйте позже');
                    reject(new Error(err));
                }
            };

            xhr.onerror = () => {
                LoadingOverlay.hide(modal);
                showNotification('Ошибка сети при сохранении галереи');
                reject(new Error('Network error'));
            };

            xhr.onabort = () => {
                LoadingOverlay.hide(modal);
                showNotification('Сохранение было отменено');
                reject(new Error('Abort'));
            };

            xhr.send(formData);
        });
    } catch (err) {
        LoadingOverlay.hide(modal);
        throw err;
    }
}
