async function saveBlock(formData) {
    try {
        console.log("Отправка данных:", [...formData.entries()]);
        const response = await fetch("/mixlink/save_block", {
            method: "POST",
            body: formData
        });

        if (!response.ok) {
            const err = await response.json();
            showNotification(`Ошибка: ${err.detail || 'Не удалось сохранить блок'}`);
            return;
        }

        const result = await response.json();
        window.location.href = result.url;
    } catch (error) {
        console.error(error);
        showNotification("Не удалось сохранить блок, попробуйте позже.");
    }
}

async function deleteBlock(blockId) {
    if (!blockId) return;
    if (!confirm("Вы уверены, что хотите удалить этот блок?")) return;

    try {
        const response = await fetch(`/mixlink/delete_block`, {
            method: "DELETE",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ id: blockId })
        });
        
        if (!response.ok) {
            const err = await response.json().catch(()=>({ detail: response.statusText }));
            console.error("Ошибка сервера:", err);
            showNotification("Ошибка при удалении блока: " + (err.detail || response.statusText));
            throw new Error(err.detail || response.statusText);
        }

        return true;
    } catch (error) {
        console.error(error);
        showNotification("Не удалось удалить блок, попробуйте позже.");
    }
}