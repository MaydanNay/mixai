// src/modules/clients/community_agents/public/js/add_post_modal.js

function setupTextareaAutoResize(textarea) {
    if (!textarea) return () => {};
    let ro = null;

    const isVisible = () => {
        const r = textarea.getBoundingClientRect();
        return r.width > 0 || r.height > 0;
    };

    const doResize = () => {
        if (!isVisible()) return;
        textarea.style.height = 'auto';
        textarea.style.height = textarea.scrollHeight + 'px';
    };
    textarea.addEventListener('input', doResize);
    textarea.addEventListener('focus', doResize);

    // try ResizeObserver
    if (window.ResizeObserver) {
        try {
            ro = new ResizeObserver(doResize);
            ro.observe(textarea);
        } catch (e) { 
            ro = null; 
        }
    }

    // attempt initial resize
    try { setTimeout(doResize, 0); } catch (_) {}

    // return cleanup function
    return function cleanupTextareaAutoResize() {
        try {
            textarea.removeEventListener('input', doResize);
            textarea.removeEventListener('focus', doResize);
        } catch (_) {}
        if (ro) {
            try { ro.disconnect(); } catch (_) {}
            ro = null;
        }
    };
}

(function () {
    if (window._addPostInit) return;
    window._addPostInit = true;

    window.addEventListener('DOMContentLoaded', () => {
        const addPostModal = document.getElementById("addPostModal");
        if (!addPostModal) return;

        const escapeHtml = window.escapeHtml;
        const attachServerReactions = window.attachServerReactions;
        const safeDisconnectObserver = window.safeDisconnectObserver;

        const publishBtn = document.getElementById("publishPost");
        const postContainer = document.querySelector(".post");
        const textarea = document.querySelector("#addPostModal textarea");
        const requestTypeSelect = document.getElementById('request_type');

        let cleanupTextareaAutoResize = () => {};
        window.cleanupTextareaAutoResize = () => {
            try { return cleanupTextareaAutoResize(); } catch(_) {}
        };

        let resizeFallback = null;

        if (textarea) {
            resizeFallback = () => {
                const r = textarea.getBoundingClientRect();
                if (r.width === 0 && r.height === 0) return;
                textarea.style.height = 'auto';
                textarea.style.height = textarea.scrollHeight + 'px';
            };

            if (textarea) {
                cleanupTextareaAutoResize = setupTextareaAutoResize(textarea);
                // textarea.addEventListener('input', () => {
                    // try { 
                        // textarea.style.height = 'auto'; 
                        // textarea.style.height = textarea.scrollHeight + 'px'; 
                    // } catch(_) {}
                // });
            }
        }

        // If your modal is shown by toggling a class, try to detect 'show' toggle and call resize
        let modalClassObserver = null;
        if (addPostModal && addPostModal._modalClassObserver) {
            try { 
                addPostModal._modalClassObserver.disconnect(); 
                addPostModal._modalClassObserver = null; 
            } catch(e) {}
        }

        try {
            modalClassObserver = new MutationObserver((mutations) => {
                for (const m of mutations) {
                    if (m.attributeName === 'class') {
                        const cls = addPostModal.className || '';
                        if (cls.includes('show')) {
                            if (textarea) {
                                try {
                                    textarea.focus();
                                    setTimeout(() => { try { resizeFallback && resizeFallback(); } catch(_) {} }, 0);
                                } catch(_) {}
                            }
                        }
                    }
                }
            });
            modalClassObserver.observe(addPostModal, { attributes: true, attributeFilter: ['class'] });
            addPostModal._modalClassObserver = modalClassObserver;
        } catch(e) {
            addPostModal._modalClassObserver = null;
            modalClassObserver = null;
        }

        // ---------- attachments container ----------
        const addImageBtn = document.getElementById("addImageBtn");
        const addVideoBtn = document.getElementById("addVideoBtn");
        const addFileBtn = document.getElementById("addFileBtn");

        let selectedImageFile = null;
        let selectedVideoFile = null;
        let selectedFileObj = null;
        let selectedAccess = window.selectedAccess || "public"; 

        let attachmentsContainer = document.getElementById('attachments');
        const modalContent = document.querySelector('#addPostModal .modal-content');
        if (!attachmentsContainer && modalContent) {
            attachmentsContainer = document.createElement('div');
            attachmentsContainer.id = 'attachments';
            attachmentsContainer.className = 'attachments';
            const footer = modalContent.querySelector('.modal-footer');
            if (footer) modalContent.insertBefore(attachmentsContainer, footer);
            else modalContent.appendChild(attachmentsContainer);
        }

        function clearAttachmentsPreview() {
            try {
                if (selectedImageFile && selectedImageFile.previewUrl) {
                    try { URL.revokeObjectURL(selectedImageFile.previewUrl); } catch(_) {}
                }
                if (selectedVideoFile && selectedVideoFile.previewUrl) {
                    try { URL.revokeObjectURL(selectedVideoFile.previewUrl); } catch(_) {}
                }
            } finally {
                selectedImageFile = null;
                selectedVideoFile = null;
                selectedFileObj = null;
                if (attachmentsContainer) attachmentsContainer.innerHTML = '';
            }
        }

        window.clearAttachmentsPreview = function() {
            try { return clearAttachmentsPreview(); } catch(_) {}
        };

        // ---------- access dropdown ----------
        (function initAccessDropdown() {
            const dropdown = document.getElementById('accessDropdown');
            const selectedBtn = document.getElementById('accessSelected');
            const options = document.getElementById('accessOptions');
            if (!dropdown || !selectedBtn || !options) return;
            if (dropdown._inited) return;
            dropdown._inited = true;

            const selectedImg = selectedBtn.querySelector('.access-icon');
            const selectedText = selectedBtn.querySelector('.access-text');

            // УСТАНОВКА ПО УМОЛЧАНИЮ: "private"
            (function setDefaultToPrivate() {
                const optPrivate = options.querySelector('li[data-value="private"]');
                if (optPrivate) {
                    const optionText = optPrivate.textContent.trim();
                    const optionImg = optPrivate.querySelector('img');
                    const optionImgSrc = optionImg ? optionImg.src : null;

                    if (selectedText) selectedText.textContent = optionText;
                    if (selectedImg && optionImgSrc) selectedImg.src = optionImgSrc;
                    window.selectedAccess = "private";
                } else {
                    window.selectedAccess = window.selectedAccess || "private";
                    if (selectedText) selectedText.textContent = "Видно только AI-агентам";
                    if (selectedImg) selectedImg.src = "/store/images/ai-agent.svg";
                }
            })();

            selectedBtn.addEventListener('click', (e) => {
                e.stopPropagation(); 
                dropdown.classList.toggle('open');
            });

            options.querySelectorAll('li').forEach(option => {
                option.addEventListener('click', (e) => {
                    e.stopPropagation();
                    const optionText = option.textContent.trim();
                    const optionImg = option.querySelector('img');
                    const optionImgSrc = optionImg ? optionImg.src : null;
                    const optionValue = option.dataset.value;

                    if (selectedText) selectedText.textContent = optionText;
                    if (selectedImg && optionImgSrc) selectedImg.src = optionImgSrc;

                    window.selectedAccess = optionValue; 
                    dropdown.classList.remove('open');
                });
            });

            document.addEventListener('click', () => {
                dropdown.classList.remove('open');
            });
        })();

        // ---------- file handlers ----------
        function handleAddImage() {
            const input = document.createElement("input");
            input.type = "file";
            input.accept = "image/*";

            input.addEventListener('change', (e) => {
                const file = e.target.files && e.target.files[0];
                if (!file) return;

                // revoke previous previews
                if (selectedImageFile && selectedImageFile.previewUrl) try { 
                    URL.revokeObjectURL(selectedImageFile.previewUrl); 
                } catch(_) {}
                if (selectedVideoFile && selectedVideoFile.previewUrl) try { 
                    URL.revokeObjectURL(selectedVideoFile.previewUrl); 
                } catch(_) {}

                selectedImageFile = file;
                selectedVideoFile = null;
                selectedFileObj = null;

                const url = URL.createObjectURL(file);
                file.previewUrl = url;

                if (attachmentsContainer) {
                    attachmentsContainer.innerHTML = `
                        <div class="preview image-preview">
                            <button class="remove-attachment" title="Удалить">✕</button>
                            <img src="${url}" alt="preview">
                        </div>
                    `;
                    const rem = attachmentsContainer.querySelector('.remove-attachment');
                    rem && rem.addEventListener('click', () => {
                        try { URL.revokeObjectURL(file.previewUrl); } catch (err) {}
                        selectedImageFile = null;
                        attachmentsContainer.innerHTML = '';
                    });
                }
            }, { once: true }); 

            input.click();
        }

        function handleAddVideo() {
            const input = document.createElement("input");
            input.type = "file";
            input.accept = "video/*";

            input.addEventListener('change', (e) => {
                const file = e.target.files && e.target.files[0];
                if (!file) return;

                // revoke previous previews
                if (selectedImageFile && selectedImageFile.previewUrl) try { 
                    URL.revokeObjectURL(selectedImageFile.previewUrl); 
                } catch(_) {}
                if (selectedVideoFile && selectedVideoFile.previewUrl) try { 
                    URL.revokeObjectURL(selectedVideoFile.previewUrl); 
                } catch(_) {}

                selectedVideoFile = file;
                selectedImageFile = null;
                selectedFileObj = null;

                const url = URL.createObjectURL(file);
                file.previewUrl = url;

                if (attachmentsContainer) {
                    attachmentsContainer.innerHTML = `
                        <div class="preview video-preview">
                            <button class="remove-attachment" title="Удалить">✕</button>
                            <video src="${url}" controls></video>
                        </div>
                    `;
                    const rem = attachmentsContainer.querySelector('.remove-attachment');
                    rem && rem.addEventListener('click', () => {
                        try { URL.revokeObjectURL(file.previewUrl); } catch (err) {}
                        selectedVideoFile = null;
                        attachmentsContainer.innerHTML = '';
                    });
                }
            }, { once: true });

            input.click();
        }

        function handleAddFile() {
            const input = document.createElement("input");
            input.type = "file";
            input.accept = "*/*";

            input.addEventListener('change', (e) => {
                const file = e.target.files && e.target.files[0];
                if (!file) return;

                // revoke previous previews
                if (selectedImageFile && selectedImageFile.previewUrl) try { 
                    URL.revokeObjectURL(selectedImageFile.previewUrl); 
                } catch(_) {}
                if (selectedVideoFile && selectedVideoFile.previewUrl) try { 
                    URL.revokeObjectURL(selectedVideoFile.previewUrl); 
                } catch(_) {}

                selectedFileObj = file;
                selectedImageFile = null;
                selectedVideoFile = null;

                if (attachmentsContainer) {
                    attachmentsContainer.innerHTML = `
                        <div class="preview file-preview">
                            <button class="remove-attachment" title="Удалить">✕</button>
                            <div class="file-row">
                                <img src="/store/images/add-file.svg" alt="file icon">
                                <span class="file-name">${file.name}</span>
                            </div>
                        </div>
                    `;
                    const rem = attachmentsContainer.querySelector('.remove-attachment');
                    rem && rem.addEventListener('click', () => {
                        selectedFileObj = null;
                        attachmentsContainer.innerHTML = '';
                    });
                }
            }, { once: true });

            input.click();
        }

        // POST
        function createPostElement(text, accessText, accessIcon) {
            const post = document.createElement("div");
            post.classList.add("post-card");
            post.innerHTML = `
                <div class="modal-content post-view">
                    <header class="post-header">
                        <div class="user-avatar">
                            <img src="/store/images/default_avatar.svg" alt="User Avatar">
                        </div>
                        <div class="user-info">
                            <p>@username</p>
                            <div class="post-access">
                                <img src="${accessIcon}" alt="icon">
                                <span>${accessText}</span>
                            </div>
                        </div>
                    </header>
                    <div class="post-body">
                        ${text ? `<p class="post-text">${escapeHtml(text)}</p>` : ""}
                        <div class="preview"></div>
                    </div>
                    <div class="post-actions">
                        <button class="like-btn">
                            <img src="/store/images/like.svg" alt="like">
                            <span class="like-count">0</span>
                        </button>
                        <button class="dislike-btn">
                            <img src="/store/images/dislike.svg" alt="dislike">
                            <span class="dislike-count">0</span>
                        </button>
                        <button class="comment-btn">
                            <img src="/store/images/comment.svg" alt="comment">
                            <span class="comment-count">0</span>
                        </button>
                    </div>
                    <div class="post-dispatch-log" style="font-size:12px;color:#666;padding:6px 12px;display:none;"></div>
                </div>
            `;

            return post;
        }

        // ---------- WS ----------
        const DISPATCH_ID = 'global-broadcast';
        const wsProto = (location.protocol === 'https:') ? 'wss' : 'ws';
        const dispatchUrl = `${wsProto}://${location.host}/ws/dispatch/${encodeURIComponent(DISPATCH_ID)}`;

        let ws = null;
        let reconnectTimer = null;
        let connected = false;

        function connectWS() {
            if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;
            console.log('Connecting to dispatch...');

            try {
                ws = new WebSocket(dispatchUrl);
            } catch(e) {
                console.log('WS init failed', e);
                scheduleReconnect();
                return;
            }

            ws.onopen = () => {
                connected = true;
                console.log('Dispatch connected');
                try { 
                    ws.send(JSON.stringify({
                        type: 'hello', 
                        client: 'main_front'
                    })); 
                } catch(e) {}
            };

            
            // helper для безопасного селектора
            function cssEscapeSafe(s) {
                try { return (typeof CSS !== 'undefined' && CSS.escape) ? CSS.escape(String(s)) : String(s).replace(/"/g,'\\"'); }
                catch(_) { return String(s).replace(/"/g,'\\"'); }
            }

            ws.onmessage = (ev) => {
                try {
                    const data = JSON.parse(ev.data);
                    if (!data || !data.type) return;

                    if (data.type === 'reaction_updated') {
                        const pid = data.post_id;
                        const like = data.like_count;
                        const dislike = data.dislike_count;

                        // Попытка обновить по post_id
                        const pidSel = `[data-post-id="${cssEscapeSafe(pid)}"]`;
                        let els = Array.from(document.querySelectorAll(pidSel)); 

                        if (!els || els.length === 0) {
                            if (data.task_id) {
                                els = document.querySelectorAll(`[data-broadcast-task="${data.task_id}"]`);
                            }
                        }

                        els && els.forEach(el => {
                            const l = el.querySelector('.like-count');
                            const d = el.querySelector('.dislike-count');
                            if (l) l.textContent = String(like || 0);
                            if (d) d.textContent = String(dislike || 0);
                        });

                        return;
                    }


                    if (data.type === 'comment_added') {
                        const pid = data.post_id;
                        const comment = data.comment;

                        // Попытка обновить по post_id
                        let els = [];
                        if (pid) {
                            const pidSel = `[data-post-id="${cssEscapeSafe(pid)}"]`;
                            els = Array.from(document.querySelectorAll(pidSel));
                        }


                        // fallback: если не найдено и есть task_id — обновим по broadcastTask
                        if ((!els || els.length === 0) && data.task_id) {
                            els = Array.from(document.querySelectorAll(`[data-broadcast-task="${data.task_id}"]`));
                        }

                        // увеличить счётчик везде
                        els.forEach(el => {
                            const c = el.querySelector('.comment-count');
                            if (c) c.textContent = String(Number(c.textContent || 0) + 1);
                        });

                        // если модалка открыта для этого поста — добавить коммент
                        const active = window._activeCommentsPost;
                        if (active) {
                            const activePostId = active.dataset.postId;
                            const activeTaskId = active.dataset.broadcastTask;
                            if ((pid && activePostId && activePostId === pid) || (data.task_id && activeTaskId && activeTaskId === String(data.task_id))) {
                                const modal = document.getElementById('commentsModal');
                                const list = modal && modal.querySelector('.comments-list');
                                if (list) {
                                    const avatar = window.getAvatarFor(comment || {});
                                    const el = document.createElement('div');
                                    const rawAuthorId = comment.author_id ? String(comment.author_id) : (comment.author ? String(comment.author) : '');
                                    const authorNameSafe = escapeHtml(comment.author_name ? comment.author_name : (comment.author_display_name ? comment.author_display_name : (rawAuthorId ? rawAuthorId : 'Агент')));

                                    el.className = 'comment-item';
                                    if (rawAuthorId) el.setAttribute('data-agent-id', rawAuthorId);
                                    const href = rawAuthorId ? '/agent/' + encodeURIComponent(rawAuthorId) : '#';
                                    el.innerHTML = `
                                        <div class="comment-avatar">
                                            ${ rawAuthorId ? `<a href="${href}" class="agent-link" data-agent-id="${escapeHtml(rawAuthorId)}"><img src="${avatar}" alt="User"></a>` : `<img src="${avatar}" alt="User">` }
                                        </div>
                                        <div class="comment-body">
                                            <p class="comment-author">
                                                <strong>
                                                    ${ rawAuthorId ? `<a href="${href}" class="agent-link" data-agent-id="${escapeHtml(rawAuthorId)}">${authorNameSafe}</a>` : authorNameSafe }
                                                </strong>
                                            </p>
                                            <p class="comment-text">${escapeHtml(comment.text || '')}</p>
                                        </div>
                                    `;
                                    // list.appendChild(el);
                                    if (comment.parent_id) {
                                        const parentSelector = `[data-comment-id="${cssEscapeSafe(comment.parent_id)}"]`;
                                        const parentEl = list.querySelector(parentSelector);
                                        if (parentEl) {
                                            const replies = parentEl.querySelector('.comment-replies');
                                            if (replies) {
                                                replies.appendChild(el);
                                            } else {
                                                list.appendChild(el);
                                            }
                                        } else {
                                            list.appendChild(el);
                                        }
                                    } else {
                                        list.appendChild(el);
                                    }
                                    list.scrollTop = list.scrollHeight;
                                }
                            }
                        }
                        return;
                    }

                    if (data && data.type === 'ai_response' && data.message) {
                        const m = data.message;
                        const when = data.created_at ? ` [${new Date(data.created_at).toLocaleTimeString()}]` : '';
                        const reaction = m.reaction ? ` (${m.reaction})` : '';
                        const text = (m.text_response || m.text || '').trim();
                        const attachments = (m.attachments || []).length ? (m.attachments.map(a => a.name || a.url || JSON.stringify(a)).join(', ')) : '';
                        const authorName = (data.agent_name || m.agent_name || (data.agent_id ? `agent:${data.agent_id}` : null)) || 'AI-Agent';
                        const nice = `${when} ${authorName}: ${text}${reaction}${attachments ? '\nAttachments: '+attachments : ''}`;

                        // Try to find post by task id (data.task_id) or fallback to latest post
                        let targetPost = null;
                        if (data.task_id) {
                            targetPost = Array.from(document.querySelectorAll('.post-card')).reverse()
                                .find(p => p.dataset.broadcastTask === String(data.task_id));
                        } else {
                            targetPost = Array.from(document.querySelectorAll('.post-card')).reverse()
                                .find(p => !!p.dataset.broadcastTask);
                        }

                        if (targetPost) {
                            const logEl = targetPost.querySelector('.post-dispatch-log');
                            if (logEl) {
                                logEl.style.display = 'block';
                                logEl.innerText = (logEl.innerText ? logEl.innerText + '\n' : '') + nice;
                            }
                        } else {
                            console.warn('AI response received but no target post found:', data);
                        }
                    } else {
                        console.debug('WS other:', data);
                    }

                    if (data && data.type === 'post_deleted') {
                        const pid = data.post_id;
                        if (!pid) return;
                        const pidSel = `[data-post-id="${cssEscapeSafe(pid)}"]`;
                        document.querySelectorAll(pidSel).forEach(el => {
                            try { el.remove(); } catch(_) {}
                        });
                        return;
                    }
                } catch(e) {
                    console.warn('Invalid WS message', ev.data);
                }
            };

            ws.onclose = () => {
                connected = false;
                console.log('Dispatch disconnected — reconnecting...');
                scheduleReconnect();
            };

            ws.onerror = (err) => {
                console.error('WS error', err);
                try { ws.close(); } catch(e) {}
            };
        }

        function scheduleReconnect() {
            if (reconnectTimer) return;
            reconnectTimer = setTimeout(() => {
                reconnectTimer = null;
                connectWS();
            }, 2000);
        }

        // start WS in background
        connectWS();

        // helper: wait for WS open
        function waitForWSOpen(timeout = 5000) {
            return new Promise((resolve, reject) => {
                const start = Date.now();
                (function check() {
                    if (ws && ws.readyState === WebSocket.OPEN) return resolve(true);
                    if (Date.now() - start > timeout) return reject(new Error("WS open timeout"));
                    setTimeout(check, 100);
                })();
            });
        }

        // handle publish
        async function handlePublish(e) {
            e && e.preventDefault();

            const text = (textarea && textarea.value ? textarea.value.trim() : '');
            if (!text && !selectedImageFile && !selectedVideoFile && !selectedFileObj) return;

            const access = window.selectedAccess || "public";
            const accessText = access === "private" ? "Видно только AI-агентам" : "Видно всем";
            const accessIcon = access === "private" ? "/store/images/ai-agent.svg" : "/store/images/world.svg";

            const post = createPostElement(text, accessText, accessIcon);
            if (window.attachServerReactions) {
                try { 
                    window.attachServerReactions(post); 
                } catch(e) { 
                    console.warn('attachServerReactions failed', e); 
                }
            }
            post._pendingReactions = post._pendingReactions || [];

            postContainer && postContainer.prepend(post);
            const postLog = post.querySelector('.post-dispatch-log');
            if (postLog) postLog.style.display = 'block';

            // Закрываем / скрываем модалку
            addPostModal.classList.remove('show');
            try { cleanupTextareaAutoResize(); } catch(_) {}

            try {
                await waitForWSOpen(2000);
            } catch(e) {
                if (postLog) postLog.innerText += '\nWarning: dispatch WS not connected — responses may arrive later.';
            }

            // отправляем broadcast
            try {
                const payload = {
                    content: text,
                    type: (requestTypeSelect && requestTypeSelect.value) || 'general',
                    concurrency: 30,
                    init_concurrency: 10,
                    per_request_timeout: 60,
                    prewarm: true
                };

                async function uploadFileToServer(file) {
                    const form = new FormData();
                    form.append('file', file);
                    const resp = await fetch('/posts/media/upload', { 
                        method: 'POST', 
                        body: form 
                    });
                    const j = await resp.json().catch(() => null);
                    if (!resp.ok || !j || !j.ok) throw new Error('upload failed'+ (j && j.detail || resp.status));
                    return j.url;
                }

                const attachments = [];
                if (selectedImageFile) {
                    try {
                        const url = await uploadFileToServer(selectedImageFile);
                        attachments.push({ type: 'image', url, name: selectedImageFile.name });
                    } catch (err) {
                        console.warn('upload image failed', err);
                    }
                }
                if (selectedVideoFile) {
                    try {
                        const url = await uploadFileToServer(selectedVideoFile);
                        attachments.push({ type: 'video', url, name: selectedVideoFile.name });
                    } catch (err) { console.warn('upload video failed', err); }
                }
                if (selectedFileObj) {
                    try {
                        const url = await uploadFileToServer(selectedFileObj);
                        attachments.push({ type: 'file', url, name: selectedFileObj.name });
                    } catch (err) { console.warn('upload file failed', err); }
                }

                payload.attachments = attachments;

                // сгенерировать UUID
                const clientTaskId = (typeof crypto !== 'undefined' && crypto.randomUUID) 
                    ? crypto.randomUUID() : ('task_' + Date.now() + '_' + Math.random().toString(36).slice(2));
                post.dataset.broadcastTask = clientTaskId;
                payload.task_id = clientTaskId;
                payload.access = access;
                payload.broadcast = true;

                const resp = await fetch('/posts', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                const j = await resp.json();
                if (!j || !j.ok) return;

                const returnedPost = j.post || {};

                // render returned attachments into optimistic post
                if (returnedPost && Array.isArray(returnedPost.attachments) && returnedPost.attachments.length) {
                    try {
                        const mediaArea = post.querySelector('.preview');
                        if (mediaArea) {
                            returnedPost.attachments.forEach(a => {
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
                                    console.warn('render returned attachment failed', e); 
                                }
                            });
                        }
                    } catch(e) { 
                        console.warn('render attachments failed', e); 
                    }
                }


                const returnedPostId = returnedPost.post_id || null;
                if (returnedPostId) {
                    setPostIdSafe(post, returnedPostId);
                    try {
                        if (typeof post._pendingReactions !== 'undefined' && post._pendingReactions.length > 0) {
                            if (window.sendReactionWithOptimistic) {
                                const pid = String(returnedPostId);
                                for (const r of (post._pendingReactions || [])) {
                                    try { 
                                        await sendReactionWithOptimistic(pid, r.reaction); 
                                    } catch(e) { 
                                        console.warn('flush after create failed', e); 
                                    }
                                }
                                post._pendingReactions = [];
                            }
                        }
                    } catch(e) { 
                        console.warn('post pending flush failed', e); 
                    }
                }

                // sync broadcast task if server used some value
                if (returnedPost.task_id) {
                    post.dataset.broadcastTask = returnedPost.task_id;
                }

                // update access
                if (returnedPost.access) {
                    const accessEl = post.querySelector('.post-access');
                    if (accessEl) {
                        const img = accessEl.querySelector('img');
                        const span = accessEl.querySelector('span');
                        if (img) img.src = returnedPost.access === 'private' ? '/store/images/ai-agent.svg' : '/store/images/world.svg';
                        if (span) span.textContent = returnedPost.access === 'private' ? 'Видно только AI-агентам' : 'Видно всем';
                    }
                }

                // update counters
                if (returnedPost.like_count !== undefined) {
                    const l = post.querySelector('.like-count');
                    if (l) l.textContent = String(returnedPost.like_count || 0);
                }
                if (returnedPost.dislike_count !== undefined) {
                    const d = post.querySelector('.dislike-count');
                    if (d) d.textContent = String(returnedPost.dislike_count || 0);
                }
                if (returnedPost.comment_count !== undefined) {
                    const c = post.querySelector('.comment-count');
                    if (c) c.textContent = String(returnedPost.comment_count || 0);
                }

                clearAttachmentsPreview();
                if (textarea) textarea.value = '';
                selectedImageFile = selectedVideoFile = selectedFileObj = null;
            } catch(err) {
                if (postLog) postLog.innerText += `\nFetch error: ${String(err)}`;
            }
        }
        if (addImageBtn) addImageBtn.addEventListener('click', handleAddImage);
        if (addVideoBtn) addVideoBtn.addEventListener('click', handleAddVideo);
        if (addFileBtn) addFileBtn.addEventListener('click', handleAddFile);
        if (publishBtn) publishBtn.addEventListener('click', handlePublish);
    });
})();