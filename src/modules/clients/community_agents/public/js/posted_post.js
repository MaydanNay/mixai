// src/modules/clients/community_agents/public/js/posted_post.js

(function() {
    if (window._postsLoaderInited) return;
    window._postsLoaderInited = true;

    document.addEventListener('DOMContentLoaded', () => {
        const postContainer = document.querySelector('.post');
        if (!postContainer) return;

        function escapeHtml(s) {
        return String(s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
        }

        function createPostElementFromServer(p) {
        const text = p.content || '';
        const accessIcon = (p.access === 'private') ? '/store/images/ai-agent.svg' : '/store/images/world.svg';
        const accessText = (p.access === 'private') ? 'Видно только AI-агентам' : 'Видно всем';

        const post = document.createElement('div');
        post.classList.add('post-card');
        if (p.id) post.dataset.postId = p.id;
        // backend returns task_id in record; _record_to_dict maps to "broadcast_task": r["task_id"]
        post.dataset.broadcastTask = p.broadcast_task || p.task_id || '';

        post.innerHTML = `
            <div class="modal-content post-view">
            <header class="post-header">
                <div class="user-avatar"><img src="/store/images/defult_avatar.svg" alt="User Avatar"></div>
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
                <button class="like-btn"><img src="/store/images/like.svg" alt="like"><span class="like-count">${p.like_count||0}</span></button>
                <button class="dislike-btn"><img src="/store/images/dislike.svg" alt="dislike"><span class="dislike-count">${p.dislike_count||0}</span></button>
                <button class="comment-btn"><img src="/store/images/comment.svg" alt="comment"><span class="comment-count">${p.comment_count||0}</span></button>
            </div>
            <div class="post-dispatch-log" style="font-size:12px;color:#666;padding:6px 12px;display:none;"></div>
            </div>
        `;
        return post;
        }

        function initPostActions(post) {
        const likeBtn = post.querySelector(".like-btn");
        const dislikeBtn = post.querySelector(".dislike-btn");
        const likeCount = likeBtn?.querySelector(".like-count");
        const dislikeCount = dislikeBtn?.querySelector(".dislike-count");
        let liked = false, disliked = false;
        if (!likeBtn || !dislikeBtn) return;

        likeBtn.addEventListener("click", () => {
            const n = Number(likeCount.textContent || 0);
            if (!liked) { liked = true; likeCount.textContent = String(n + 1); if (disliked){ disliked = false; dislikeCount.textContent = String(Math.max(0, Number(dislikeCount.textContent||0) - 1)); } }
            else { liked = false; likeCount.textContent = String(Math.max(0, n - 1)); }
        });

        dislikeBtn.addEventListener("click", () => {
            const n = Number(dislikeCount.textContent || 0);
            if (!disliked) { disliked = true; dislikeCount.textContent = String(n + 1); if (liked){ liked = false; likeCount.textContent = String(Math.max(0, Number(likeCount.textContent||0) - 1)); } }
            else { disliked = false; dislikeCount.textContent = String(Math.max(0, n - 1)); }
        });

        // open comments modal when clicking comment button
        const commentBtn = post.querySelector('.comment-btn');
        if (commentBtn) {
            commentBtn.addEventListener('click', () => {
            const evt = new MouseEvent('click', { bubbles: true });
            // reuse existing listener in comment_modal.js (it looks for .comment-btn click)
            commentBtn.dispatchEvent(evt);
            });
        }
        }

        async function loadPosts(limit = 50, offset = 0) {
        try {
            const resp = await fetch(`/posts?limit=${limit}&offset=${offset}`);
            if (!resp.ok) {
            console.warn('posts load failed', resp.status);
            return;
            }
            const j = await resp.json();
            if (!j || !j.ok || !Array.isArray(j.posts)) {
            console.warn('unexpected posts response', j);
            return;
            }
            // clear existing server-rendered posts if any (avoid duplicates on hot reload)
            // keep client-created posts (have no data-post-id) if you want; here we only append server ones
            j.posts.forEach(p => {
            const el = createPostElementFromServer(p);
            initPostActions(el);
            // newest first
            postContainer.prepend(el);
            });
        } catch (e) {
            console.error('loadPosts error', e);
        }
        }

        loadPosts();
    });
})();



// const postContainer = document.querySelector(".post");

// function initPostActions(post) {
//     const likeBtn = post.querySelector(".like-btn");
//     const dislikeBtn = post.querySelector(".dislike-btn");
//     const likeCount = likeBtn?.querySelector(".like-count");
//     const dislikeCount = dislikeBtn?.querySelector(".dislike-count");

//     let liked = false;
//     let disliked = false;

//     if (likeBtn && dislikeBtn) {
//         likeBtn.addEventListener("click", () => {
//             if (!liked) {
//                 liked = true;
//                 likeCount.textContent++;
//                 if (disliked) {
//                     disliked = false;
//                     dislikeCount.textContent--;
//                 }
//             } else {
//                 liked = false;
//                 likeCount.textContent--;
//             }
//         });

//         dislikeBtn.addEventListener("click", () => {
//             if (!disliked) {
//                 disliked = true;
//                 dislikeCount.textContent++;
//                 if (liked) {
//                     liked = false;
//                     likeCount.textContent--;
//                 }
//             } else {
//                 disliked = false;
//                 dislikeCount.textContent--;
//             }
//         });
//     }
// }

// document.querySelectorAll(".post-card").forEach(initPostActions);
