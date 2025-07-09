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
    window.location.href = result.url;
}

export async function deleteBlock(blockId, signal) {
    if (!blockId) return;
    if (!confirm("Вы уверены?")) return;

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
    return true;
}