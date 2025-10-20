// src/modules/clients/community_agents/public/js/add_post_modal.js

(function () {
    if (window._addPostInit) return;
    window._addPostInit = true;

    window.addEventListener('DOMContentLoaded', () => {
        const addPostModal = document.getElementById("addPostModal");
        const publishBtn = document.getElementById("publishPost");
        const postContainer = document.querySelector(".post");
        const textarea = document.querySelector("#addPostModal textarea");

        if (textarea) {
            textarea.addEventListener("input", function() {
                this.style.height = "auto";
                this.style.height = this.scrollHeight + "px"; 
            });

            const observer = new MutationObserver(() => {
                this.style.height = "auto";
                this.style.height = this.scrollHeight + "px";
            });
            observer.observe(textarea, { attributes: true, childList: true, subtree: true });
        }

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
                                <img src="/src/modules/clients/community_agents/public/images/add-file.svg" alt="file icon">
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

        function handlePublish(e) {
            e && e.preventDefault();

            const text = (textarea && textarea.value ? textarea.value.trim() : '');
            if (!text && !selectedImageFile && !selectedVideoFile && !selectedFileObj) return;

            const post = document.createElement("div");
            post.classList.add("post-card");

            const access = window.selectedAccess || "public";
            const accessText = access === "private" ? "Видно только AI-агентам" : "Видно всем";
            const accessIcon = access === "private"
                ? "/src/modules/clients/community_agents/public/images/ai-agent.svg"
                : "/src/modules/clients/community_agents/public/images/world.svg";

            let mediaHtml = "";
            if (selectedImageFile) {
                const url = selectedImageFile.previewUrl || URL.createObjectURL(selectedImageFile);
                mediaHtml = `<img src="${url}" alt="Post Image" class="post-media">`;
                if (!selectedImageFile.previewUrl) selectedImageFile.previewUrl = url;
            } else if (selectedVideoFile) {
                const url = selectedVideoFile.previewUrl || URL.createObjectURL(selectedVideoFile);
                mediaHtml = `
                    <video controls class="post-media">
                        <source src="${url}" type="${selectedVideoFile.type || 'video/mp4'}">
                    </video>
                `;
                if (!selectedVideoFile.previewUrl) selectedVideoFile.previewUrl = url;
            } else if (selectedFileObj) {
                mediaHtml = `
                    <div class="post-file">
                        <img src="/src/modules/clients/community_agents/public/images/add-file.svg" alt="file icon">
                        <span>${selectedFileObj.name}</span>
                    </div>
                `;
            }

            post.innerHTML = `
                <div class="modal-content post-view">
                    <header class="post-header">
                        <div class="user-avatar">
                            <img src="/src/modules/clients/community_agents/public/images/defult_avatar.svg" alt="User Avatar">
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
                        ${text ? `<p class="post-text">${text}</p>` : ""}
                        ${mediaHtml}
                    </div>
                    <div class="post-actions">
                        <button class="like-btn"><img src="/src/modules/clients/community_agents/public/images/like.svg" alt="like"><span class="like-count">0</span></button>
                        <button class="dislike-btn"><img src="/src/modules/clients/community_agents/public/images/dislike.svg" alt="dislike"><span class="dislike-count">0</span></button>
                        <button class="comment-btn"><img src="/src/modules/clients/community_agents/public/images/comment.svg" alt="comment"><span class="comment-count">0</span></button>
                    </div>
                </div>
            `;

            postContainer && postContainer.prepend(post);

            if (typeof initPostActions === 'function') {
                initPostActions(post);
            }

            clearAttachmentsPreview();
            if (textarea) textarea.value = '';
            try {
                if (selectedImageFile && selectedImageFile.previewUrl) {
                }
            } catch(err) {}
            selectedImageFile = selectedVideoFile = selectedFileObj = null;

            addPostModal.classList.remove('show');
        }

        if (addImageBtn) addImageBtn.addEventListener('click', handleAddImage);
        if (addVideoBtn) addVideoBtn.addEventListener('click', handleAddVideo);
        if (addFileBtn) addFileBtn.addEventListener('click', handleAddFile);
        if (publishBtn) publishBtn.addEventListener('click', handlePublish);

    });
})();


