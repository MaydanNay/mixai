// src/modules/clients/community_agents/public/js/add_post_modal.js

(function () {
    if (window._addPostInit) return;
    window._addPostInit = true;

    window.addEventListener('DOMContentLoaded', () => {
        const addPostModal = document.getElementById("addPostModal");
        const publishBtn = document.getElementById("publishPost");
        const postContainer = document.querySelector(".post");
        const textarea = document.querySelector("#addPostModal textarea");
        const dispatchStatusEl = document.getElementById('dispatchStatus');
        const requestTypeSelect = document.getElementById('request_type');
        
        if (textarea) {
            textarea.addEventListener("input", function() {
                this.style.height = "auto";
                this.style.height = this.scrollHeight + "px"; 
            });

            // const observer = new MutationObserver(() => {
            //     this.style.height = "auto";
            //     this.style.height = this.scrollHeight + "px";
            // });
            const observer = new MutationObserver(() => {
                try {
                    textarea.style.height = "auto";
                    textarea.style.height = textarea.scrollHeight + "px";
                } catch (err) {
                    console.warn("Resize observer error:", err);
                }
            });
            observer.observe(textarea, { attributes: true, childList: true, subtree: true });
        }

        // attachments setup
        const addImageBtn = document.getElementById("addImageBtn");
        const addVideoBtn = document.getElementById("addVideoBtn");
        const addFileBtn = document.getElementById("addFileBtn");

        if (!addPostModal) return;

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
            if (attachmentsContainer) attachmentsContainer.innerHTML = '';
        }

        (function initAccessDropdown() {
            const dropdown = document.getElementById('accessDropdown');
            const selectedBtn = document.getElementById('accessSelected');
            const options = document.getElementById('accessOptions');
            if (!dropdown || !selectedBtn || !options) return;
            if (dropdown._inited) return;
            dropdown._inited = true;

            const selectedImg = selectedBtn.querySelector('.access-icon');
            const selectedText = selectedBtn.querySelector('.access-text');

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

        // --- file handlers (kept) ---
        function handleAddImage() {
            const input = document.createElement("input");
            input.type = "file";
            input.accept = "image/*";

            input.addEventListener('change', (e) => {
                const file = e.target.files && e.target.files[0];
                if (!file) return;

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

        // POST creation U
        function createPostElement(text, accessText, accessIcon) {
            const post = document.createElement("div");
            post.classList.add("post-card");

            post.innerHTML = `
                <div class="modal-content post-view">
                    <header class="post-header">
                        <div class="user-avatar">
                            <img src="/store/images/defult_avatar.svg" alt="User Avatar">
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
                        <div class="post-media-area"></div>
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

        // escape helper
        function escapeHtml(s) {
            return String(s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
        }

        // post action initialization
        function initPostActions(post) {
            const likeBtn = post.querySelector(".like-btn");
            const dislikeBtn = post.querySelector(".dislike-btn");
            const likeCount = likeBtn?.querySelector(".like-count");
            const dislikeCount = dislikeBtn?.querySelector(".dislike-count");

            let liked = false;
            let disliked = false;

            if (likeBtn && dislikeBtn) {
                likeBtn.addEventListener("click", () => {
                    if (!liked) {
                        liked = true;
                        likeCount.textContent++;
                        if (disliked) {
                            disliked = false;
                            dislikeCount.textContent--;
                        }
                    } else {
                        liked = false;
                        likeCount.textContent--;
                    }
                });

                dislikeBtn.addEventListener("click", () => {
                    if (!disliked) {
                        disliked = true;
                        dislikeCount.textContent++;
                        if (liked) {
                            liked = false;
                            likeCount.textContent--;
                        }
                    } else {
                        disliked = false;
                        dislikeCount.textContent--;
                    }
                });
            }
        }

        // initialize WS client
        const DISPATCH_ID = 'global-broadcast';
        const wsProto = (location.protocol === 'https:') ? 'wss' : 'ws';
        const dispatchUrl = `${wsProto}://${location.host}/ws/dispatch/${encodeURIComponent(DISPATCH_ID)}`;

        let ws = null;
        let reconnectTimer = null;
        let connected = false;

        function setDispatchStatus(text, color = '#666', visible = true) {
            if (!dispatchStatusEl) return;
            dispatchStatusEl.style.display = visible ? 'block' : 'none';
            dispatchStatusEl.style.color = color;
            dispatchStatusEl.innerText = text;
        }

        function connectWS() {
            if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;
            setDispatchStatus('Connecting to dispatch...', '#d48000', true);

            try {
                ws = new WebSocket(dispatchUrl);
            } catch(e) {
                setDispatchStatus('WS init failed', 'red', true);
                scheduleReconnect();
                return;
            }

            ws.onopen = () => {
                connected = true;
                setDispatchStatus('Dispatch connected', 'green', true);
                try { ws.send(JSON.stringify({type: 'hello', client: 'main_front'})); } catch(e) {}
            };

            ws.onmessage = (ev) => {
                try {
                    const data = JSON.parse(ev.data);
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
                            targetPost = Array.from(document.querySelectorAll('.post-card')).reverse().find(p => p.dataset.broadcastTask === String(data.task_id));
                        }
                        if (!targetPost) {
                            targetPost = Array.from(document.querySelectorAll('.post-card')).reverse().find(p => p.dataset.broadcastTask);
                        }

                        if (targetPost) {
                            const origCommentBtn = targetPost.querySelector('.comment-btn');
                            const origCommentCountEl = origCommentBtn && origCommentBtn.querySelector('.comment-count');
                            if (origCommentCountEl) {
                                origCommentCountEl.textContent = String(Number(origCommentCountEl.textContent || 0) + 1);
                            }

                            // add small log into post-dispatch-log
                            const logEl = targetPost.querySelector('.post-dispatch-log');
                            if (logEl) {
                                logEl.style.display = 'block';
                                logEl.innerText = (logEl.innerText ? logEl.innerText + '\n' : '') + nice;
                            }

                            // if comments modal open for this post — append comment into modal list
                            try {
                                const active = window._activeCommentsPost;
                                const modal = document.getElementById('commentsModal');
                                const modalCommentsList = modal && modal.querySelector('.comments-list');

                                if (active && active === targetPost && modal && modalCommentsList) {
                                    const authorNameForComment = (data.agent_name || m.agent_name || (data.agent_id ? `agent:${data.agent_id}` : null)) || 'AI-Agent';
                                    const agentIdForComment = data.agent_id || null;

                                    const el = document.createElement('div');
                                    el.className = 'comment-item';
                                    if (agentIdForComment) el.dataset.agentId = agentIdForComment;

                                    el.innerHTML = `
                                        <div class="comment-avatar">
                                            <img src="/store/images/defult_avatar.svg" alt="Agent">
                                        </div>
                                        <div class="comment-body">
                                            <p class="comment-author"><strong>${escapeHtml(authorNameForComment)}</strong></p>
                                            <p class="comment-text">${escapeHtml(text)}</p>
                                        </div>
                                    `;
                                    modalCommentsList.appendChild(el);
                                    modalCommentsList.scrollTop = modalCommentsList.scrollHeight;
                                }
                            } catch(e) {}
                        } else {
                            console.warn('AI response received but no target post found:', data);
                        }
                    } else {
                        console.debug('WS other:', data);
                    }
                } catch(e) {
                    console.warn('Invalid WS message', ev.data);
                }
            };

            ws.onclose = () => {
                connected = false;
                setDispatchStatus('Dispatch disconnected — reconnecting...', '#d48000', true);
                scheduleReconnect();
            };

            ws.onerror = (err) => {
                console.error('WS error', err);
                setDispatchStatus('Dispatch WS error', 'red', true);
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

        // handle publish: sends broadcast_message, attaches task_id to post
        async function handlePublish(e) {
            e && e.preventDefault();

            const text = (textarea && textarea.value ? textarea.value.trim() : '');
            if (!text && !selectedImageFile && !selectedVideoFile && !selectedFileObj) return;

            const access = window.selectedAccess || "public";
            const accessText = access === "private" ? "Видно только AI-агентам" : "Видно всем";
            const accessIcon = access === "private" ? "/store/images/ai-agent.svg" : "/store/images/world.svg";

            const post = createPostElement(text, accessText, accessIcon);
            postContainer && postContainer.prepend(post);
            initPostActions(post);

            // show small dispatch log area
            const postLog = post.querySelector('.post-dispatch-log');
            if (postLog) {
                postLog.style.display = 'block';
                postLog.innerText = 'Broadcast: starting...';
            }

            clearAttachmentsPreview();
            if (textarea) textarea.value = '';
            selectedImageFile = selectedVideoFile = selectedFileObj = null;
            addPostModal.classList.remove('show');

            // try to ensure WS connected but do not block publish completely if WS not ready
            try {
                await waitForWSOpen(2000);
            } catch(e) {
                if (postLog) postLog.innerText += '\nWarning: dispatch WS not connected — responses may arrive later.';
            }

            // send broadcast request to server
            try {
                const payload = {
                    content: text,
                    type: (requestTypeSelect && requestTypeSelect.value) || 'other',
                    concurrency: 30,
                    init_concurrency: 10,
                    per_request_timeout: 60,
                    prewarm: true
                };

                const resp = await fetch('/broadcast_message', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });

                const j = await resp.json();
                if (!j || !j.ok) {
                    if (postLog) postLog.innerText += `\nBroadcast error: ${j && j.error ? j.error : 'status ' + resp.status}`;
                    return;
                }

                const taskId = j.task_id;
                if (taskId) {
                    post.dataset.broadcastTask = taskId;
                    if (postLog) postLog.innerText += `\ntask_id = ${taskId}. Ждём сообщений от агентов...`;
                } else {
                    if (postLog) postLog.innerText += '\nNo task_id returned from server.';
                }
            } catch(err) {
                if (postLog) postLog.innerText += `\nFetch error: ${String(err)}`;
            }
        }

        // wire buttons
        if (addImageBtn) addImageBtn.addEventListener('click', handleAddImage);
        if (addVideoBtn) addVideoBtn.addEventListener('click', handleAddVideo);
        if (addFileBtn) addFileBtn.addEventListener('click', handleAddFile);
        if (publishBtn) publishBtn.addEventListener('click', handlePublish);
    });
})();






















//         function handlePublish(e) {
//             e && e.preventDefault();

//             const text = (textarea && textarea.value ? textarea.value.trim() : '');
//             if (!text && !selectedImageFile && !selectedVideoFile && !selectedFileObj) return;

//             const post = document.createElement("div");
//             post.classList.add("post-card");

//             const access = window.selectedAccess || "public";
//             const accessText = access === "private" ? "Видно только AI-агентам" : "Видно всем";
//             const accessIcon = access === "private" ? "/store/images/ai-agent.svg" : "/store/images/world.svg";

//             let mediaHtml = "";
//             if (selectedImageFile) {
//                 const url = selectedImageFile.previewUrl || URL.createObjectURL(selectedImageFile);
//                 mediaHtml = `<img src="${url}" alt="Post Image" class="post-media">`;
//                 if (!selectedImageFile.previewUrl) selectedImageFile.previewUrl = url;
//             } else if (selectedVideoFile) {
//                 const url = selectedVideoFile.previewUrl || URL.createObjectURL(selectedVideoFile);
//                 mediaHtml = `
//                     <video controls class="post-media">
//                         <source src="${url}" type="${selectedVideoFile.type || 'video/mp4'}">
//                     </video>
//                 `;
//                 if (!selectedVideoFile.previewUrl) selectedVideoFile.previewUrl = url;
//             } else if (selectedFileObj) {
//                 mediaHtml = `
//                     <div class="post-file">
//                         <img src="/store/images/add-file.svg" alt="file icon">
//                         <span>${selectedFileObj.name}</span>
//                     </div>
//                 `;
//             }

//             post.innerHTML = `
//                 <div class="modal-content post-view">
//                     <header class="post-header">
//                         <div class="user-avatar">
//                             <img src="/store/images/defult_avatar.svg" alt="User Avatar">
//                         </div>
//                         <div class="user-info">
//                             <p>@username</p>
//                             <div class="post-access">
//                                 <img src="${accessIcon}" alt="icon">
//                                 <span>${accessText}</span>
//                             </div>
//                         </div>
//                     </header>
//                     <div class="post-body">
//                         ${text ? `<p class="post-text">${text}</p>` : ""}
//                         ${mediaHtml}
//                     </div>
//                     <div class="post-actions">
//                         <button class="like-btn"><img src="/store/images/like.svg" alt="like"><span class="like-count">0</span></button>
//                         <button class="dislike-btn"><img src="/store/images/dislike.svg" alt="dislike"><span class="dislike-count">0</span></button>
//                         <button class="comment-btn"><img src="/store/images/comment.svg" alt="comment"><span class="comment-count">0</span></button>
//                     </div>
//                 </div>
//             `;

//             postContainer && postContainer.prepend(post);

//             if (typeof initPostActions === 'function') {
//                 initPostActions(post);
//             }

//             clearAttachmentsPreview();
//             if (textarea) textarea.value = '';
//             try {
//                 if (selectedImageFile && selectedImageFile.previewUrl) {
//                     // тут что должно быть?
//                 }
//             } catch(err) {}
//             selectedImageFile = selectedVideoFile = selectedFileObj = null;

//             addPostModal.classList.remove('show');
//         }

//         if (addImageBtn) addImageBtn.addEventListener('click', handleAddImage);
//         if (addVideoBtn) addVideoBtn.addEventListener('click', handleAddVideo);
//         if (addFileBtn) addFileBtn.addEventListener('click', handleAddFile);
//         if (publishBtn) publishBtn.addEventListener('click', handlePublish);

//     });
// })();


