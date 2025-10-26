// src/modules/clients/community_agents/public/js/posted_post.js

// --- Helpers: безопасная установка/получение postId и broadcastTask ---
function setPostIdSafe(el, id) {
    try {
        if (!el || !(el instanceof HTMLElement)) return;

        // allow numbers/strings
        if (id === null || id === undefined) return;
        if (typeof id === 'number' || typeof id === 'string') {
            const s = String(id);
            el.dataset.postId = s;
            try { el.setAttribute('data-post-id', s); } catch(_) {}
            return;
        }

        // если передали объект { post_id: ... } — попробуем вытащить
        if (typeof id === 'object') {
            if (id.post_id) {
                const s = String(id.post_id);
                el.dataset.postId = s;
                try { el.setAttribute('data-post-id', s); } catch(_) {}
                return;
            }
        }
        console.warn('Ignored attempt to set non-string postId:', id, el);
        console.trace();
    } catch (err) {
        console.warn('setPostIdSafe error', err);
    }
}

function getPostIdFromElement(el) {
    try {
        if (!el) return null;
        let v = (el.dataset && el.dataset.postId) ? el.dataset.postId : (el.getAttribute ? el.getAttribute('data-post-id') : null);
        if (!v) return null;
        return String(v);
    } catch (err) {
        return null;
    }
}


(function() {
    if (window._postsLoaderInited) return;
    window._postsLoaderInited = true;

    document.addEventListener('DOMContentLoaded', () => {
        const postContainer = document.querySelector('.post');
        if (!postContainer) return;

        const escapeHtml = window.escapeHtml;

        function createPostElementFromServer(p) {
            const text = p.content || '';
            const accessIcon = (p.access === 'private') ? '/store/images/ai-agent.svg' : '/store/images/world.svg';
            const accessText = (p.access === 'private') ? 'Видно только AI-агентам' : 'Видно всем';
            const avatarSrc = window.getAvatarFor(p || {});

            const post = document.createElement('div');
            post.classList.add('post-card');

            // сервер возвращает post_id; поддерживаем также старый id как fallback
            const serverPostId = p.post_id || null;
            if (serverPostId) setPostIdSafe(post, serverPostId);

            post.dataset.broadcastTask = p.broadcast_task || p.task_id || '';
            post.innerHTML = `
                <div class="modal-content post-view">
                <header class="post-header">
                    <div class="user-avatar">
                        <img src="${avatarSrc}" alt="User Avatar">
                    </div>
                    <div class="user-info">
                        <p>@username</p>
                        <div class="post-access">
                            <img src="${accessIcon}" alt="icon"><span>${accessText}</span>
                        </div>
                    </div>
                </header>
                <div class="post-body">
                    ${ text ? `<p class="post-text">${escapeHtml(text)}</p>` : '' }
                    <div class="post-media-area"></div>
                </div>
                <div class="post-actions">
                    <button class="like-btn">
                        <img src="/store/images/like.svg" alt="like">
                        <span class="like-count">${p.like_count||0}</span>
                    </button>
                    <button class="dislike-btn">
                        <img src="/store/images/dislike.svg" alt="dislike">
                        <span class="dislike-count">${p.dislike_count||0}</span>
                    </button>
                    <button class="comment-btn">
                        <img src="/store/images/comment.svg" alt="comment">
                        <span class="comment-count">${p.comment_count||0}</span>
                    </button>
                </div>
                <div class="post-dispatch-log" style="font-size:12px;color:#666;padding:6px 12px;display:none;"></div>
                </div>
            `;

            const mediaArea = post.querySelector('.post-media-area');
            if (mediaArea && Array.isArray(p.attachments) && p.attachments.length) {
                p.attachments.forEach(a => {
                    try {
                        if ((a.type === 'image') || (a.url && /\.(jpe?g|png|gif|webp)$/i.test(a.url))) {
                            const img = document.createElement('img');
                            img.src = a.url;
                            img.alt = a.name || '';
                            img.className = 'post-media-img';
                            mediaArea.appendChild(img);
                        } else if ((a.type === 'video') || (a.url && /\.(mp4|webm)$/i.test(a.url))) {
                            const v = document.createElement('video');
                            v.src = a.url;
                            v.controls = true;
                            v.className = 'post-media-video';
                            mediaArea.appendChild(v);
                        } else {
                            const link = document.createElement('a');
                            link.href = a.url;
                            link.target = '_blank';
                            link.textContent = a.name || 'file';
                            mediaArea.appendChild(link);
                        }
                    } catch(e) { 
                        console.warn('render attachment failed', e); 
                    }
                });
            }

            return post;
        }

        async function loadPosts(limit = 50, offset = 0) {
            try {
                const resp = await fetch(`/posts?limit=${limit}&offset=${offset}`);
                if (!resp.ok) {
                    console.warn('posts load failed', resp.status);
                    return
                }
                const j = await resp.json();
                if (!j || !j.ok || !Array.isArray(j.posts)) {
                    console.warn('unexpected posts response', j);
                    return;
                }
                j.posts.forEach(p => {
                    const el = createPostElementFromServer(p);
                    postContainer.prepend(el);
                    if (window.attachServerReactions) window.attachServerReactions(el);
                });
            } catch (e) {
                console.error('loadPosts error', e);
            }
        }
        loadPosts();

        // Открывать комментарии при клике на карточку поста (кроме кликов по кнопкам/ссылкам)
        document.addEventListener('click', function(e) {
            try {
                const post = e.target.closest && e.target.closest('.post-card');
                if (!post) return;

                // Не открываем, если клик был по элементам управления внутри .post-actions
                if (e.target.closest('.post-actions')) return;

                // Не открываем, если клик по кнопке, ссылке, remove-attachment и т.п.
                if (e.target.closest('button') || e.target.closest('a') || e.target.closest('.remove-attachment')) return;

                // Если это клон внутри модалки комментариев — не открываем (во избежание рекурсий)
                if (post.classList && post.classList.contains('in-comments-modal')) return;

                // Вызов существующей функции, которая уже показывает модалку
                if (typeof openCommentsModal === 'function') {
                    openCommentsModal(post);
                } else {
                    setTimeout(() => {
                        if (typeof openCommentsModal === 'function') {
                            openCommentsModal(post);
                        }
                    }, 50);
                }
            } catch (err) {
                console.warn('open-on-post-click handler failed', err);
            }
        });

    });
})();


window.sendReactionWithOptimistic = async function sendReactionWithOptimistic(postId, reaction) {
    // поддерживаем разные входные значения: строка, число, DOM-элемент
    let pid = null;
    if (!postId) {
        console.warn('sendReactionWithOptimistic called with empty postId', postId);
        return false;
    }
    if (typeof postId === 'string' || typeof postId === 'number') {
        pid = String(postId);
    } else if (postId instanceof HTMLElement) {
        pid = getPostIdFromElement(postId);
    } else if (typeof postId === 'object' && postId.post_id) {
        pid = String(postId.post_id);
    } else {
        console.warn('sendReactionWithOptimistic called with unsupported postId type:', postId);
        console.trace();
        return false;
    }

    if (!pid) {
        console.warn('sendReactionWithOptimistic resolved to empty pid from', postId);
        return false;
    }

    // безопастно экранируем для селектора
    let escapedPid;
    try {
        if (typeof CSS !== 'undefined' && typeof CSS.escape === 'function') escapedPid = CSS.escape(pid);
        else escapedPid = pid.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
    } catch (_) {
        escapedPid = pid.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
    }

    let els = [];
    try {
        els = Array.from(document.querySelectorAll(`[data-post-id="${escapedPid}"]`));
    } catch (err) {
        console.warn('querySelectorAll failed for post id', pid, err);
        // fallback: поиск по dataset вручную
        els = Array.from(document.querySelectorAll('.post-card')).filter(e => getPostIdFromElement(e) === pid);
    }

    if (!els || els.length === 0) {
        // возможно post находится в процессе создания — просто вернуть false
        // но всё ещё логируем для отладки
        // console.debug('No elements found for pid', pid);
    }

    const oldValues = els.map(el => ({
        el,
        like: Number(el.querySelector('.like-count')?.textContent || 0),
        dislike: Number(el.querySelector('.dislike-count')?.textContent || 0)
    }));

    // optimistic update
    els.forEach((el, idx) => {
        const l = el.querySelector('.like-count');
        const d = el.querySelector('.dislike-count');
        if (reaction === 1 && l) l.textContent = String(oldValues[idx].like + 1);
        if (reaction === -1 && d) d.textContent = String(oldValues[idx].dislike + 1);
    });

    let ok = false;
    try {
        const resp = await fetch(`/posts/${encodeURIComponent(pid)}/reaction`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({reaction})
        });
        const j = await resp.json().catch(()=>null);
        if (!resp.ok || !j || !j.ok) throw new Error('reaction failed');

        if (j.like_count !== undefined && j.dislike_count !== undefined) {
            els.forEach(el => {
                const l = el.querySelector('.like-count');
                const d = el.querySelector('.dislike-count');
                if (l) l.textContent = String(j.like_count);
                if (d) d.textContent = String(j.dislike_count);
            });
        }
        ok = true;
    } catch (err) {
        // rollback
        oldValues.forEach(v => {
            const l = v.el.querySelector('.like-count');
            const d = v.el.querySelector('.dislike-count');
            if (l) l.textContent = String(v.like);
            if (d) d.textContent = String(v.dislike);
        });
        console.warn('reaction failed, rolled back', err);
    }
    return ok;
};


/* === POST MENU PLUGIN ===*/
(function () {
    if (window._postMenuInited) return;
    window._postMenuInited = true;

    function createMenuForPost(post) {
        if (!post || post._menuInitialized) return;
        post._menuInitialized = true;

        // wrapper
        const wrapper = document.createElement('div');
        wrapper.className = 'post-menu-wrapper';

        // button (three vertical dots)
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'post-menu-btn';
        btn.setAttribute('aria-haspopup', 'true');
        btn.setAttribute('aria-expanded', 'false');
        btn.title = 'Меню поста';
        btn.innerHTML = '&#8942;'; // ⋮

        // menu container
        const menu = document.createElement('div');
        menu.className = 'post-menu';
        menu.setAttribute('role', 'menu');

        // delete item
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'menu-item delete';
        del.innerText = 'Удалить';
        del.setAttribute('role', 'menuitem');

        // (в будущем можно добавлять другие пункты)
        menu.appendChild(del);
        wrapper.appendChild(btn);
        wrapper.appendChild(menu);

        // вставляем wrapper в пост (в начало .modal-content или в post)
        const content = post.querySelector('.modal-content') || post;
        if (content) {
            content.style.position = content.style.position || 'relative';
            content.appendChild(wrapper);
        } else {
            post.appendChild(wrapper);
        }

        // Toggle menu
        function closeMenu() {
            menu.classList.remove('show');
            btn.setAttribute('aria-expanded', 'false');
        }
        function openMenu() {
            menu.classList.add('show');
            btn.setAttribute('aria-expanded', 'true');
        }
        btn.addEventListener('click', (ev) => {
            ev.stopPropagation(); // важно: не открывать комментарии
            if (menu.classList.contains('show')) closeMenu();
            else openMenu();
        });

        // клик вне — закрыть
        document.addEventListener('click', (ev) => {
            if (!wrapper.contains(ev.target)) closeMenu();
        });

        // Предотвратить всплытие кликов внутри меню (чтобы не открывалась модалка комментариев)
        menu.addEventListener('click', (ev) => {
            ev.stopPropagation();
        });

        // Delete handler
        del.addEventListener('click', async (ev) => {
            ev.stopPropagation();
            closeMenu();

            // Подтверждение
            const ok = window.confirm('Удалить этот пост? Это действие необратимо.');
            if (!ok) return;

            const postId = post.dataset.postId || post.getAttribute('data-post-id') || null;
            const parent = post.parentNode;
            const nextSibling = post.nextSibling;

            // optimistic remove from DOM
            try {
                if (postId) {
                    // удаляем визуально
                    parent && parent.removeChild(post);

                    // отправляем запрос на удаление
                    const resp = await fetch(`/posts/${encodeURIComponent(postId)}`, {
                        method: 'DELETE',
                        headers: {'Content-Type': 'application/json'},
                    });
                    if (!resp.ok) {
                        if (parent) parent.insertBefore(post, nextSibling);
                        const text = await resp.text().catch(()=>null);
                        alert('Удаление не удалось: ' + (text || resp.statusText || resp.status));
                        return;
                    }
                    // успешно удалено — ничего не делать
                } else {
                    // нет post_id — просто убираем карточку
                    parent && parent.removeChild(post);
                }
            } catch (err) {
                // восстановление и сообщение об ошибке
                try { parent && parent.insertBefore(post, nextSibling); } catch(_) {}
                console.warn('delete post failed', err);
                alert('Ошибка при удалении поста');
            }
        });
    }

    // Инициализатор существующих карточек
    try {
        const existing = document.querySelectorAll('.post-card');
        existing.forEach(p => createMenuForPost(p));
    } catch(e) {}

    // MutationObserver: отслеживаем добавление новых карточек
    try {
        const container = document.querySelector('.post') || document.body;
        const mo = new MutationObserver((mutations) => {
            for (const m of mutations) {
                for (const n of m.addedNodes) {
                    try {
                        if (!(n instanceof HTMLElement)) continue;
                        if (n.classList && n.classList.contains('post-card')) {
                            createMenuForPost(n);
                        } else {
                            // возможно добавлен wrapper, ищем вложенные пост-card
                            const nested = n.querySelector && n.querySelectorAll && n.querySelectorAll('.post-card');
                            if (nested && nested.length) nested.forEach(p=>createMenuForPost(p));
                        }
                    } catch (err) {
                        console.warn('post-menu observer error', err);
                    }
                }
            }
        });
        mo.observe(container, { childList: true, subtree: true });
        window._postMenuObserver = mo;
    } catch (e) {
        console.warn('post-menu: mutation observer failed', e);
    }
})();
