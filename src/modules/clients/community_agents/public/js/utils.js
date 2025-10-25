// src/modules/clients/community_agents/public/js/utils.js

(function(){
    if (window._communityUtilsInited) return;
    window._communityUtilsInited = true;

    window.escapeHtml = function(s){
        return String(s === undefined || s === null ? '' : s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    };

    // Безопасный query
    window.q = function(sel, root=document) { 
        try { 
            return root.querySelector(sel); 
        } catch(e) { 
            return null; 
        } 
    };

    window.qAll = function(sel, root=document) { 
        try { 
            return Array.from(root.querySelectorAll(sel)); 
        } catch(e) { 
            return []; 
        } 
    };

    // Универсальная функция обновления счётчиков по post_id
    window.updateCounts = function(postId, {like, dislike, comment} = {}){
        if (!postId) return;
        document.querySelectorAll(`[data-post-id="${postId}"]`).forEach(el=>{
            if (like !== undefined) {
                const l = el.querySelector('.like-count'); if (l) l.textContent = String(like);
            }
            if (dislike !== undefined) {
                const d = el.querySelector('.dislike-count'); if (d) d.textContent = String(dislike);
            }
            if (comment !== undefined) {
                const c = el.querySelector('.comment-count'); if (c) c.textContent = String(comment);
            }
        });
    };

    // attachServerReactions: переносим сюда, делает optimistic UI и flush pending
    window.attachServerReactions = function attachServerReactions(post){
        if (!post) return;
        if (post._reactionsAttached) return;
        post._reactionsAttached = true;
        post._pendingReactions = post._pendingReactions || [];

        const likeBtn = post.querySelector('.like-btn');
        const dislikeBtn = post.querySelector('.dislike-btn');
        if (!likeBtn || !dislikeBtn) return;

        async function flushPendingReactions(){
            const pid = post.dataset.postId;
            if (!pid || !post._pendingReactions || post._pendingReactions.length === 0) return;
            for (const r of post._pendingReactions) {
                try { 
                    await window.sendReactionWithOptimistic(pid, r.reaction); 
                } catch(e) { 
                    console.warn('flush pending reaction failed', e); 
                }
            }
            post._pendingReactions = [];
        }

        try {
            const obs = new MutationObserver((mutations)=>{
                for (const m of mutations) {
                    if (m.attributeName === 'data-post-id') {
                        flushPendingReactions().catch(()=>{});
                    }
                }
            });
            obs.observe(post, { attributes: true, attributeFilter: ['data-post-id'] });
            post._pendingObserver = obs;
        } catch(e) {}

        likeBtn.addEventListener('click', async ()=>{
            const postId = getPostIdFromElement(post);
            if (!postId) {
                post._pendingReactions.push({ reaction: 1 });
                const l = post.querySelector('.like-count'); 
                if (l) l.textContent = String(Number(l.textContent || 0) + 1);
                return;
            }
            await window.sendReactionWithOptimistic(postId, 1);
        });

        dislikeBtn.addEventListener('click', async ()=>{
            const postId = getPostIdFromElement(post);
            if (!postId) {
                post._pendingReactions.push({ reaction: -1 });
                const d = post.querySelector('.dislike-count'); 
                if (d) d.textContent = String(Number(d.textContent || 0) + 1);
                return;
            }
            await window.sendReactionWithOptimistic(postId, -1);
        });
    };

    // safe cleanup helper
    window.safeDisconnectObserver = function(el) {
        try{
            if (!el) return;
            if (el._pendingObserver) { 
                el._pendingObserver.disconnect(); 
                el._pendingObserver = null; 
            }
            if (el._postIdObserver) { 
                el._postIdObserver.disconnect(); 
                el._postIdObserver = null; 
            }
        } catch(e) {}
    };

    window.isValidAvatarUrl = function(u){
        if (!u) return false;
        try {
            u = String(u).trim();
            return /^\/(?!\/)[^\s].*$/.test(u)
                || /^\/\/[^\s].*$/.test(u)
                || /^https?:\/\//i.test(u);
        } catch(e) { return false; }
    };


    window.getAvatarFor = function(srcObj = {}){
        if (!srcObj) srcObj = {};
        const candidates = [
            srcObj.author_avatar, srcObj.agent_avatar, srcObj.avatar,
            srcObj.author && srcObj.author.avatar, srcObj.agent && srcObj.agent.avatar,
            srcObj.user && srcObj.user.avatar,
            srcObj.authorAvatar, srcObj.agentAvatar
        ];
        for (const v of candidates) {
            if (v && window.isValidAvatarUrl(v)) return v;
        }
        const g = (srcObj.author_gender || srcObj.agent_gender || srcObj.gender || (srcObj.author && srcObj.author.gender) || '').toString().trim().toLowerCase();
        if (g) {
            if (g.startsWith('f') || g.indexOf('жен') !== -1) return '/store/images/default_female_avatar.svg';
            if (g.startsWith('m') || g.indexOf('муж') !== -1) return '/store/images/default_male_avatar.svg';
        }
        return '/store/images/default_avatar.svg';
    };
})();
