// src/modules/clients/community_agents/public/js/comment_modal.js

(function () {
    function openCommentsModal(post) {
        if (!post) return;

        const modal = document.getElementById('commentsModal');
        if (!modal) return;

        const postView = window.q('.comments-post-view', modal);
        const commentsList = window.q('.comments-list', modal);
        const textarea = window.q('textarea', modal);
        const sendBtn = window.q('.comment-input button', modal);

        const escapeHtml = window.escapeHtml;
        const attachServerReactions = window.attachServerReactions;

        window._activeCommentsPost = post;

        postView.innerHTML = '';
        commentsList.innerHTML = '';
        
        let _commentsLoadToken = 0;

        async function loadExistingComments(postId) {
            if (!postId) return;
            const token = ++_commentsLoadToken;

            try {
                // попробуем получить уже готовое дерево
                let resp = await fetch(`/posts/${encodeURIComponent(postId)}/comments_tree`);
                let j = null;
                if (resp.ok) {
                    j = await resp.json().catch(() => null);
                    if (token !== _commentsLoadToken) return;
                    if (j && j.ok && Array.isArray(j.comments)) {
                        commentsList.innerHTML = '';
                        j.comments.forEach(root => {
                            const el = renderCommentTree(root);
                            commentsList.appendChild(el);
                        });
                        commentsList.scrollTop = commentsList.scrollHeight;
                        return;
                    }
                }

                // fallback — получить flat список и собрать дерево на клиенте
                resp = await fetch(`/posts/${encodeURIComponent(postId)}/comments`);
                j = await resp.json().catch(() => null);
                if (token !== _commentsLoadToken) return;
                if (resp.ok && j && j.ok && Array.isArray(j.comments)) {
                    const flat = j.comments;
                    const tree = buildCommentsTree(flat);
                    commentsList.innerHTML = '';
                    tree.forEach(root => {
                        const el = renderCommentTree(root);
                        commentsList.appendChild(el);
                    });
                    commentsList.scrollTop = commentsList.scrollHeight;
                }
            } catch(e) { 
                console.warn('load comments failed', e); 
            }
        }

        // build tree from flat array: expects items with comment_id (or id) and parent_id
        function buildCommentsTree(flat) {
            const map = new Map();
            const roots = [];

            // normalize ids to strings for stable lookup; copy nodes
            flat.forEach(orig => {
                const id = (orig.comment_id !== undefined ? String(orig.comment_id) : (orig.id !== undefined ? String(orig.id) : null));
                if (!id) return;
                const node = Object.assign({}, orig);
                node.children = [];
                map.set(id, node);
            });

            map.forEach(node => {
                const parentIdRaw = node.parent_id ?? node.parentId ?? null;
                const parentId = parentIdRaw !== null && parentIdRaw !== undefined ? String(parentIdRaw) : null;
                if (parentId && map.has(parentId)) {
                    map.get(parentId).children.push(node);
                } else {
                    roots.push(node);
                }
            });

            return roots;
        }


        // render single node and recursively its children
        function renderCommentTree(c) {
            const el = renderCommentItem(c);

            // ensure we have a replies container
            const replies = el.querySelector('.comment-replies');
            if (Array.isArray(c.children) && c.children.length) {
                c.children.forEach(child => {
                    try {
                        const childEl = renderCommentTree(child);
                        replies.appendChild(childEl);
                    } catch(err) {
                        console.warn('render child failed', err, child);
                    }
                });
            }
            return el;
        }

        function renderCommentItem(c) {
            const avatar = window.getAvatarFor(c || {});
            const authorIdRaw = c.author_id ? String(c.author_id) : (c.author ? String(c.author) : '');
            const authorName = c.author_name ? String(c.author_name) : (c.author_display_name ? String(c.author_display_name) : (authorIdRaw ? authorIdRaw : 'Агент'));
            const authorNameEsc = escapeHtml(authorName);
            const commentTextEsc = escapeHtml(c.text || '');

            const el = document.createElement('div');
            el.className = 'comment-item';
            if (authorIdRaw) el.setAttribute('data-agent-id', authorIdRaw);
            if (c.comment_id) el.setAttribute('data-comment-id', String(c.comment_id));

            // avatar block
            const avatarDiv = document.createElement('div');
            avatarDiv.className = 'comment-avatar';
            const img = document.createElement('img');
            img.src = avatar;
            img.alt = authorNameEsc;
            if (authorIdRaw) {
                const a = document.createElement('a');
                a.className = 'agent-link';
                a.dataset.agentId = authorIdRaw;
                a.href = '/agent/' + encodeURIComponent(authorIdRaw);
                a.appendChild(img);
                avatarDiv.appendChild(a);
            } else {
                avatarDiv.appendChild(img);
            }

            // body block
            const body = document.createElement('div');
            body.className = 'comment-body';
            const pAuthor = document.createElement('p');
            pAuthor.className = 'comment-author';
            const strong = document.createElement('strong');

            if (authorIdRaw) {
                const a2 = document.createElement('a');
                a2.className = 'agent-link';
                a2.dataset.agentId = authorIdRaw;
                a2.href = '/agent/' + encodeURIComponent(authorIdRaw);
                a2.innerHTML = authorNameEsc;
                strong.appendChild(a2);
            } else {
                strong.innerHTML = authorNameEsc;
            }
            pAuthor.appendChild(strong);

            const pText = document.createElement('p');
            pText.className = 'comment-text';
            pText.innerHTML = commentTextEsc;

            // actions: like/dislike/reply
            const actions = document.createElement('div');
            actions.className = 'comment-actions';
            actions.innerHTML = `
                <button type="button" class="comment-like" title="Нравится">
                    <img src="/store/images/like.svg" alt="like"><span class="count like-count">0</span>
                </button>
                <button type="button" class="comment-dislike" title="Не нравится">
                    <img src="/store/images/dislike.svg" alt="dislike"><span class="count dislike-count">0</span>
                </button>
                <button type="button" class="comment-reply" title="Ответить">Ответить</button>
            `;

            // replies container (will hold nested replies visually)
            const replies = document.createElement('div');
            replies.className = 'comment-replies';

            body.appendChild(pAuthor);
            body.appendChild(pText);
            body.appendChild(actions);
            body.appendChild(replies);

            el.appendChild(avatarDiv);
            el.appendChild(body);

            return el;
        }

        const postId = post.dataset.postId;
        loadExistingComments(postId);
        
        let postIdObserver = null;
        if (!postId) {
            try {
                postIdObserver = new MutationObserver((mutations, observer) => {
                    if (post.dataset.postId) {
                        observer.disconnect();
                        loadExistingComments(post.dataset.postId);
                    }
                });
                postIdObserver.observe(post, { attributes: true, attributeFilter: ['data-post-id'] });
                post._postIdObserver = postIdObserver;
            } catch(e) {}
        }
        if (textarea) textarea.value = '';

        const origLikeBtn = post.querySelector('.like-btn');
        const origDislikeBtn = post.querySelector('.dislike-btn');
        const origCommentBtn = post.querySelector('.comment-btn');
        const origLikeCountEl = origLikeBtn && origLikeBtn.querySelector('.like-count');
        const origDislikeCountEl = origDislikeBtn && origDislikeBtn.querySelector('.dislike-count');
        const origCommentCountEl = origCommentBtn && origCommentBtn.querySelector('.comment-count');

        const clone = post.cloneNode(true);
        clone.dataset.postId = post.dataset.postId;
        clone.classList.add('in-comments-modal');
        if (window.attachServerReactions) {
            try { window.attachServerReactions(clone); } catch(e) {}
        }

        postView.appendChild(clone);

        // keep counts in sync
        const cloneLikeBtn = clone.querySelector('.like-btn');
        const cloneDislikeBtn = clone.querySelector('.dislike-btn');
        const cloneCommentBtn = clone.querySelector('.comment-btn');
        const cloneLikeCountEl = cloneLikeBtn && cloneLikeBtn.querySelector('.like-count');
        const cloneDislikeCountEl = cloneDislikeBtn && cloneDislikeBtn.querySelector('.dislike-count');
        const cloneCommentCountEl = cloneCommentBtn && cloneCommentBtn.querySelector('.comment-count');

        if (origLikeCountEl && cloneLikeCountEl) cloneLikeCountEl.textContent = origLikeCountEl.textContent || '0';
        if (origDislikeCountEl && cloneDislikeCountEl) cloneDislikeCountEl.textContent = origDislikeCountEl.textContent || '0';
        if (origCommentCountEl && cloneCommentCountEl) cloneCommentCountEl.textContent = origCommentCountEl.textContent || '0';

        // comment action delegation inside modal
        if (!modal._clickInited) {
            modal.addEventListener('click', (ev) => {
                const likeBtn = ev.target.closest && ev.target.closest('.comment-like');
                const dislikeBtn = ev.target.closest && ev.target.closest('.comment-dislike');
                const replyBtn = ev.target.closest && ev.target.closest('.comment-reply');

                if (likeBtn || dislikeBtn) {
                    ev.preventDefault();
                    const commentEl = (likeBtn || dislikeBtn).closest('.comment-item');
                    if (!commentEl) return;
                    const commentId = commentEl.getAttribute('data-comment-id') || null;
                    const likeCountEl = commentEl.querySelector('.like-count');
                    const dislikeCountEl = commentEl.querySelector('.dislike-count');

                    // optimistic local update
                    if (likeBtn) {
                        likeCountEl.textContent = String(Number(likeCountEl.textContent || 0) + 1);
                        likeBtn.classList.add('active');
                        // try server call if endpoint exists
                        if (commentId) {
                            fetch(`/comments/${encodeURIComponent(commentId)}/reaction`, {
                                method: 'POST',
                                headers: {'Content-Type': 'application/json'},
                                body: JSON.stringify({reaction: 1})
                            }).catch(()=>{ /* ignore */ });
                        }
                    } else {
                        dislikeCountEl.textContent = String(Number(dislikeCountEl.textContent || 0) + 1);
                        dislikeBtn.classList.add('active');
                        if (commentId) {
                            fetch(`/comments/${encodeURIComponent(commentId)}/reaction`, {
                                method: 'POST',
                                headers: {'Content-Type': 'application/json'},
                                body: JSON.stringify({reaction: -1})
                            }).catch(()=>{ /* ignore */ });
                        }
                    }
                    return;
                }

                if (replyBtn) {
                    ev.preventDefault();
                    const commentEl = replyBtn.closest('.comment-item');
                    if (!commentEl) return;
                    openReplyFormFor(commentEl);
                    return;
                }
            });
            modal._clickInited = true;
        }

        function openReplyFormFor(commentEl) {
            if (!commentEl) return;
            // avoid multiple forms
            if (commentEl.querySelector('.reply-form')) {
                const ta = commentEl.querySelector('.reply-form textarea');
                try { ta.focus(); } catch(_) {}
                return;
            }

            const replies = commentEl.querySelector('.comment-replies');
            const formWrapper = document.createElement('div');
            formWrapper.className = 'reply-form';
            formWrapper.innerHTML = `
                <textarea placeholder="Ответить..." rows="1"></textarea>
                <div class="reply-actions">
                    <button type="button" class="reply-send">Отправить</button>
                    <button type="button" class="reply-cancel">Отмена</button>
                </div>
            `;
            replies.appendChild(formWrapper);

            const ta = formWrapper.querySelector('textarea');
            const btnSend = formWrapper.querySelector('.reply-send');
            const btnCancel = formWrapper.querySelector('.reply-cancel');
            if (ta) {
                ta.addEventListener('input', () => {
                    ta.style.height = 'auto';
                    ta.style.height = (ta.scrollHeight) + 'px';
                });
                try { ta.focus(); } catch(_) {}
            }

            btnCancel && btnCancel.addEventListener('click', (e) => {
                e.preventDefault();
                try { formWrapper.remove(); } catch(_) {}
            });

            btnSend && btnSend.addEventListener('click', async (e) => {
                e.preventDefault();
                const text = ta.value.trim();
                if (!text) return;

                let postId = window._activeCommentsPost && window._activeCommentsPost.dataset && window._activeCommentsPost.dataset.postId;
                if (!postId) {
                    const clonePost = modal.querySelector('.post-card.in-comments-modal');
                    if (clonePost) postId = clonePost.dataset.postId || clonePost.getAttribute('data-post-id');
                }

                // optimistic UI: add nested reply
                const replyEl = document.createElement('div');
                replyEl.className = 'reply-item';
                replyEl.innerHTML = `
                    <div class="reply-avatar">
                        <img src="/store/images/default_avatar.svg" alt="You">
                    </div>
                    <div class="reply-body">
                        <p class="reply-author"><strong>Вы</strong></p>
                        <p class="reply-text">${escapeHtml(text)}</p>
                    </div>
                `;
                replies.appendChild(replyEl);
                replies.scrollTop = replies.scrollHeight;
                ta.value = '';
                try {
                    // include parent_id if backend later supports it
                    const body = { text };
                    const parentCommentId = commentEl.getAttribute('data-comment-id');
                    if (parentCommentId) body.parent_id = parentCommentId;
                    const resp = await fetch(`/posts/${encodeURIComponent(postId)}/comments`, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify(body)
                    });
                    const j = await resp.json().catch(()=>null);
                    if (!resp.ok || !j || !j.ok) {
                        // rollback optimistic reply
                        try { replies.removeChild(replyEl); } catch(_) {}
                        alert('Не удалось отправить ответ');
                        return;
                    }
                    // if server returned created comment with id, set attribute
                    if (j && j.comment && j.comment.comment_id) {
                        replyEl.setAttribute('data-comment-id', String(j.comment.comment_id));
                    }
                    // increase parent comment counter visible in header (modal comment count in post preview handled elsewhere)
                    if (cloneCommentCountEl) cloneCommentCountEl.textContent = String(Number(cloneCommentCountEl.textContent || 0) + 1);
                    if (origCommentCountEl) origCommentCountEl.textContent = cloneCommentCountEl.textContent;
                } catch(err) {
                    try { replies.removeChild(replyEl); } catch(_) {}
                    console.warn('reply send failed', err);
                    alert('Ошибка при отправке ответа');
                } finally {
                    // remove form
                    try { formWrapper.remove(); } catch(_) {}
                }
            });
        }

        if (cloneCommentBtn && textarea) {
            cloneCommentBtn.addEventListener('click', () => {
                textarea.focus();
            });
        }

        if (sendBtn && textarea) {
            sendBtn.replaceWith(sendBtn.cloneNode(true));
            const realSend = modal.querySelector('.comment-input button');

            realSend.addEventListener('click', async () => {
                const text = textarea.value.trim();
                if (!text) return;

                const postId = window._activeCommentsPost?.dataset?.postId;
                if (!postId) return;

                const el = document.createElement('div');
                el.className = 'comment-item';
                el.innerHTML = `
                    <div class="comment-avatar">
                        <img src="/store/images/default_avatar.svg" alt="You">
                    </div>
                    <div class="comment-body">
                        <p class="comment-author"><strong>Вы</strong></p>
                        <p class="comment-text">${escapeHtml(text)}</p>
                        <div class="comment-actions">
                            <button type="button" class="comment-like"><img src="/store/images/like.svg" alt="like"><span class="count like-count">0</span></button>
                            <button type="button" class="comment-dislike"><img src="/store/images/dislike.svg" alt="dislike"><span class="count dislike-count">0</span></button>
                            <button type="button" class="comment-reply">Ответить</button>
                        </div>
                        <div class="comment-replies"></div>
                    </div>
                `;
                commentsList.appendChild(el);
                commentsList.scrollTop = commentsList.scrollHeight;

                if (cloneCommentCountEl) cloneCommentCountEl.textContent = String(Number(cloneCommentCountEl.textContent || 0) + 1);
                if (origCommentCountEl) origCommentCountEl.textContent = cloneCommentCountEl.textContent;

                textarea.value = '';

                try {
                    const resp = await fetch(`/posts/${encodeURIComponent(postId)}/comments`, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({text})
                    });
                    const j = await resp.json();
                    if (!resp.ok || !j || !j.ok) {
                        commentsList.removeChild(el);
                        if (cloneCommentCountEl) cloneCommentCountEl.textContent = String(Math.max(0, Number(cloneCommentCountEl.textContent||1)-1));
                        if (origCommentCountEl) origCommentCountEl.textContent = cloneCommentCountEl.textContent;
                        console.warn('comment save failed', j);
                        if (post._postIdObserver) { 
                            try { 
                                post._postIdObserver.disconnect(); 
                                post._postIdObserver = null; 
                            } catch(e) {} 
                        }
                        return;
                    }
                    // set comment id if returned
                    if (j.comment && j.comment.comment_id) el.setAttribute('data-comment-id', String(j.comment.comment_id));
                } catch(err) {
                    commentsList.removeChild(el);
                }
            });
        }
        modal.classList.add('show');
    }

    // existing click handlers moved to top-level event listeners to preserve original behavior
    document.addEventListener('click', (e) => {
        if (e.target.closest('.comment-btn')) {
            const post = e.target.closest('.post-card');
            if (post) openCommentsModal(post);
        }

        if (e.target.matches('.close-comments') || e.target.id === 'commentsModal') {
            const modal = document.getElementById('commentsModal');
            modal.classList.remove('show');

            try {
                const clones = modal.querySelectorAll('.post-card.in-comments-modal');
                clones.forEach(c => { try { window.safeDisconnectObserver(c); } catch(_) {} });
            } catch(_) {}

            const postView = modal && modal.querySelector('.comments-post-view');
            if (postView) postView.innerHTML = '';
            
            if (window._activeCommentsPost) {
                try { window.safeDisconnectObserver(window._activeCommentsPost); } catch(e) {}
            }
            window._activeCommentsPost = null;
        }
    });

    document.addEventListener('click', function (e) {
        const a = e.target && e.target.closest ? e.target.closest('.agent-link') : null;
        if (!a) return;
        if (e.defaultPrevented) return;
        if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        const agentId = a.dataset.agentId;
        if (!agentId) return;
        window.location.href = '/agent/' + encodeURIComponent(agentId);
    });

    // export function to window if needed
    window.openCommentsModal = openCommentsModal;
})();