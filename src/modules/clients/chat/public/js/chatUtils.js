export function inferTypeFromUrl(url = '') {
    const base = (url || '').split('?')[0];
    if (base.startsWith('data:')) {
        const mime = base.split(':')[1]?.split(';')[0] || '';
        if (mime.startsWith('image/')) return 'image';
        if (mime.startsWith('video/')) return 'video';
        if (mime.startsWith('audio/')) return 'audio';
    }
    const ext = base.split('.').pop().toLowerCase();
    if (['jpg','jpeg','png','gif','webp'].includes(ext)) return 'image';
    if (['mp4','webm','mov','3gp'].includes(ext)) return 'video';
    if (['mp3','wav','ogg','m4a'].includes(ext)) return 'audio';
    return 'file';
}

export function normalizeAttachments(atts = []) {
    return (atts || []).map(a => {
        if (!a) return null;

        // Cтрока - URL
        if (typeof a === 'string') {
            const type = inferTypeFromUrl(a);
            return { type, url: a, name: a.split('/').pop() };
        }

        // Объект {url, name, type} или file-like {type: "image/png"}
        const url = a.url || a.uri || '';
        let type = a.type || '';
        if (!type && url) type = inferTypeFromUrl(url);
        if (type && type.includes('/')) type = type.split('/')[0];
        if (type && ['image','video','audio','file'].indexOf(type) === -1) {
            type = inferTypeFromUrl(url);
        }
        return { type: type || 'file', url, name: a.name || (url.split('/').pop()) || '' };
    }).filter(Boolean);
}
