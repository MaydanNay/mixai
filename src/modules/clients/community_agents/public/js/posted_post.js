// src/modules/clients/community_agents/public/js/posted_post.js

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
            if (serverPostId) {
                post.dataset.postId = serverPostId;
                post.setAttribute('data-post-id', String(serverPostId));
            }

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
    const els = Array.from(document.querySelectorAll(`[data-post-id="${postId}"]`));
    const oldValues = els.map(el => ({
        el,
        like: Number(el.querySelector('.like-count')?.textContent || 0),
        dislike: Number(el.querySelector('.dislike-count')?.textContent || 0)
    }));

    // apply optimistic change locally
    els.forEach((el, idx) => {
        const l = el.querySelector('.like-count');
        const d = el.querySelector('.dislike-count');
        if (reaction === 1 && l) l.textContent = String(oldValues[idx].like + 1);
        if (reaction === -1 && d) d.textContent = String(oldValues[idx].dislike + 1);
    });

    // send request
    let ok = false;
    try {
        const resp = await fetch(`/posts/${encodeURIComponent(postId)}/reaction`, {
            method: 'POST', 
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({reaction})
        });
        const j = await resp.json().catch(() => null);
        if (!resp.ok || !j || !j.ok) throw new Error('reaction failed');

        // on success — if server returns proper counts, sync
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
        oldValues.forEach(v => {
            const l = v.el.querySelector('.like-count');
            const d = v.el.querySelector('.dislike-count');
            if (l) l.textContent = String(v.like);
            if (d) d.textContent = String(v.dislike);
        });
        console.warn('reaction failed, rolled back', err);
    }
    return ok;
}