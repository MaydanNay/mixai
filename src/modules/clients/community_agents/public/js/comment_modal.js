// src/modules/clients/community_agents/public/js/comment_modal.js

function openCommentsModal(post) {
    if (!post) return;

    const modal = document.getElementById('commentsModal');
    if (!modal) return;

    // const postView = modal.querySelector('.comments-post-view');
    // const commentsList = modal.querySelector('.comments-list');
    // const textarea = modal.querySelector('textarea');
    // const sendBtn = modal.querySelector('.comment-input button'); 

    const postView = window.q('.comments-post-view', modal);
    const commentsList = window.q('.comments-list', modal);
    const textarea = window.q('textarea', modal);
    const sendBtn = window.q('.comment-input button', modal);

    const escapeHtml = window.escapeHtml;
    const attachServerReactions = window.attachServerReactions;

    window._activeCommentsPost = post;

    postView.innerHTML = '';
    commentsList.innerHTML = '';
    
    // загрузим существующие комментарии сразу при открытии
    async function loadExistingComments(postId) {
        if (!postId) return;
        try {
            const resp = await fetch(`/posts/${encodeURIComponent(postId)}/comments`);
            const j = await resp.json();
            if (resp.ok && j && j.ok && Array.isArray(j.comments)) {
                j.comments.forEach(c => {
                    const avatar = window.getAvatarFor(c || {});
                    const el = document.createElement('div');
                    el.className = 'comment-item';
                    el.innerHTML = `
                        <div class="comment-avatar">
                            <img src="${avatar}" alt="User">
                        </div>
                        <div class="comment-body">
                            <p class="comment-author"><strong>${escapeHtml(c.author_name ? c.author_name : 'Вы')}</strong></p>
                            <p class="comment-text">${escapeHtml(c.text)}</p>
                        </div>`;
                    commentsList.appendChild(el);
                });
                commentsList.scrollTop = commentsList.scrollHeight;
            }
        } catch(e) { 
            console.warn('load comments failed', e); 
        }
    }

    const postId = post.dataset.postId;
    loadExistingComments(postId);
    
    let postIdObserver = null;
    if (!postId) {
        try {
            // Подождём появления data-post-id и затем подгрузим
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

    const cloneLikeBtn = clone.querySelector('.like-btn');
    const cloneDislikeBtn = clone.querySelector('.dislike-btn');
    const cloneCommentBtn = clone.querySelector('.comment-btn');
    const cloneLikeCountEl = cloneLikeBtn && cloneLikeBtn.querySelector('.like-count');
    const cloneDislikeCountEl = cloneDislikeBtn && cloneDislikeBtn.querySelector('.dislike-count');
    const cloneCommentCountEl = cloneCommentBtn && cloneCommentBtn.querySelector('.comment-count');

    if (origLikeCountEl && cloneLikeCountEl) cloneLikeCountEl.textContent = origLikeCountEl.textContent || '0';
    if (origDislikeCountEl && cloneDislikeCountEl) cloneDislikeCountEl.textContent = origDislikeCountEl.textContent || '0';
    if (origCommentCountEl && cloneCommentCountEl) cloneCommentCountEl.textContent = origCommentCountEl.textContent || '0';

    if (cloneLikeBtn && cloneDislikeBtn) {
        cloneLikeBtn.dataset.liked = "false";
        cloneDislikeBtn.dataset.disliked = "false";

        cloneLikeBtn.addEventListener('click', () => {
            const cloneLiked = cloneLikeBtn.dataset.liked === "true";
            const cloneDisliked = cloneDislikeBtn.dataset.disliked === "true";

            if (!cloneLiked) {
                cloneLikeBtn.dataset.liked = "true";
                cloneLikeCountEl.textContent = String(Number(cloneLikeCountEl.textContent || 0) + 1);

                if (cloneDisliked) {
                    cloneDislikeBtn.dataset.disliked = "false";
                    cloneDislikeCountEl.textContent = String(Math.max(0, Number(cloneDislikeCountEl.textContent || 0) - 1));
                }
            } else {
                cloneLikeBtn.dataset.liked = "false";
                cloneLikeCountEl.textContent = String(Math.max(0, Number(cloneLikeCountEl.textContent || 0) - 1));
            }
            if (origLikeCountEl) origLikeCountEl.textContent = cloneLikeCountEl.textContent;
            if (origDislikeCountEl) origDislikeCountEl.textContent = cloneDislikeCountEl.textContent;
        });

        cloneDislikeBtn.addEventListener('click', () => {
            const cloneLiked = cloneLikeBtn.dataset.liked === "true";
            const cloneDisliked = cloneDislikeBtn.dataset.disliked === "true";

            if (!cloneDisliked) {
                cloneDislikeBtn.dataset.disliked = "true";
                cloneDislikeCountEl.textContent = String(Number(cloneDislikeCountEl.textContent || 0) + 1);

                if (cloneLiked) {
                    cloneLikeBtn.dataset.liked = "false";
                    cloneLikeCountEl.textContent = String(Math.max(0, Number(cloneLikeCountEl.textContent || 0) - 1));
                }
            } else {
                cloneDislikeBtn.dataset.disliked = "false";
                cloneDislikeCountEl.textContent = String(Math.max(0, Number(cloneDislikeCountEl.textContent || 0) - 1));
            }

            if (origDislikeCountEl) origDislikeCountEl.textContent = cloneDislikeCountEl.textContent;
            if (origLikeCountEl) origLikeCountEl.textContent = cloneLikeCountEl.textContent;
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
                if (!resp.ok || !j.ok) {
                    commentsList.removeChild(el);
                    if (cloneCommentCountEl) cloneCommentCountEl.textContent = String(Math.max(0, Number(cloneCommentCountEl.textContent||1)-1));
                    if (origCommentCountEl) origCommentCountEl.textContent = cloneCommentCountEl.textContent;
                    console.warn('comment save failed', j);
                    
                    // when closing externally, ensure observer cleared
                    if (post._postIdObserver) { 
                        try { 
                            post._postIdObserver.disconnect(); 
                            post._postIdObserver = null; 
                        } catch(e) {} 
                    }

                    return;
                }
            } catch(err) {
                commentsList.removeChild(el);
            }
        });
    }
    modal.classList.add('show');
}

document.addEventListener('click', (e) => {
    if (e.target.closest('.comment-btn')) {
        const post = e.target.closest('.post-card');
        if (post) openCommentsModal(post);
    }

    if (e.target.matches('.close-comments') || e.target.id === 'commentsModal') {
        const modal = document.getElementById('commentsModal');
        modal.classList.remove('show');

        // disconnect observers on clones inside modal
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
