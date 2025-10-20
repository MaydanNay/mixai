// src/modules/clients/community_agents/public/js/comment_modal.js

function openCommentsModal(post) {
    const modal = document.getElementById('commentsModal');
    const postView = modal.querySelector('.comments-post-view');
    const commentsList = modal.querySelector('.comments-list');
    const textarea = modal.querySelector('textarea');
    const sendBtn = modal.querySelector('.comment-input button'); 

    // remember which post is active (so WS responses can append)
    window._activeCommentsPost = post;

    postView.innerHTML = '';
    commentsList.innerHTML = '';
    if (textarea) textarea.value = '';

    const origLikeBtn = post.querySelector('.like-btn');
    const origDislikeBtn = post.querySelector('.dislike-btn');
    const origCommentBtn = post.querySelector('.comment-btn');

    const origLikeCountEl = origLikeBtn && origLikeBtn.querySelector('.like-count');
    const origDislikeCountEl = origDislikeBtn && origDislikeBtn.querySelector('.dislike-count');
    const origCommentCountEl = origCommentBtn && origCommentBtn.querySelector('.comment-count');

    const clone = post.cloneNode(true);
    clone.classList.add('in-comments-modal');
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

        realSend.addEventListener('click', () => {
            const text = textarea.value.trim();
            if (!text) return;

            const el = document.createElement('div');
            el.className = 'comment-item';
            el.innerHTML = `
                <div class="comment-avatar">
                    <img src="/store/images/defult_avatar.svg" alt="You">
                </div>
                <div class="comment-body">
                    <p class="comment-author"><strong>Вы</strong></p>
                    <p class="comment-text">${escapeHtml(text)}</p>
                </div>
            `;
            commentsList.appendChild(el);

            if (cloneCommentCountEl) cloneCommentCountEl.textContent = String(Number(cloneCommentCountEl.textContent || 0) + 1);
            if (origCommentCountEl) origCommentCountEl.textContent = cloneCommentCountEl.textContent;

            textarea.value = '';
            commentsList.scrollTop = commentsList.scrollHeight;
        });
    }

    modal.classList.add('show');

    function escapeHtml(s) {
        return String(s)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    }
}

document.addEventListener('click', (e) => {
    if (e.target.closest('.comment-btn')) {
        const post = e.target.closest('.post-card');
        if (post) openCommentsModal(post);
    }

    // if (e.target.matches('.close-comments') || e.target.id === 'commentsModal') {
    //     document.getElementById('commentsModal').classList.remove('show');
    //     const modal = document.getElementById('commentsModal');
    //     const postView = modal && modal.querySelector('.comments-post-view');
    //     if (postView) postView.innerHTML = '';
    // }

    
    if (e.target.matches('.close-comments') || e.target.id === 'commentsModal') {
        const modal = document.getElementById('commentsModal');
        modal.classList.remove('show');
        const postView = modal && modal.querySelector('.comments-post-view');
        if (postView) postView.innerHTML = '';
        
        // clear active post reference
        window._activeCommentsPost = null;
    }
});
