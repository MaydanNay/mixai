// src/modules/clients/business_platform/public/js/agent/channelsEditor.js

(function(){
    'use strict';
    const U = window.AgentUtils || null;
    if (!U) return;

    if (window._agentChannelsQuickInit) return;
    window._agentChannelsQuickInit = true;

    const ALLOWED = ['waba', 'whatsapp', 'instagram', 'telegram'];
    const mapLabel = { 
        'waba': 'WABA', 
        'whatsapp': 'WhatsApp', 
        'instagram': 'Instagram', 
        'telegram': 'Telegram' 
    };
    const mapIcon = {
        'waba':'/mixlink/basic/images/waba-color-icon.svg',
        'whatsapp':'/mixlink/basic/images/whatsapp-color-icon.svg',
        'instagram':'/mixlink/basic/images/instagram-color-icon.svg',
        'telegram':'/mixlink/basic/images/telegram-color-icon.svg',
    };
    const mapCardIcon = {
        'waba': '/common/images/card_waba.svg',
        'whatsapp': '/common/images/card_whatsapp.svg',
        'instagram': '/common/images/card_instagram.svg',
        'telegram': '/common/images/card_telegram.svg',
    };

    const editBtn = document.getElementById('edit-channels-btn');
    const display = document.getElementById('channels-display');
    const popover = document.getElementById('channels-add-popover');
    const confirmModal = document.getElementById('channel-confirm-modal');
    if (!editBtn || !display || !popover || !confirmModal) return;
    
    let _channelsBlurOverlay = null;

    function ensureBlurOverlay() {
        if (_channelsBlurOverlay) return _channelsBlurOverlay;
        _channelsBlurOverlay = document.createElement('div');
        _channelsBlurOverlay.className = 'channels-blur-overlay';
        _channelsBlurOverlay.addEventListener('click', (e)=> {
            e.stopPropagation();
            hidePopover();
        });
        display.style.position = display.style.position || getComputedStyle(display).position || 'relative';
        display.appendChild(_channelsBlurOverlay);
        return _channelsBlurOverlay;
    }

    function showBlurInDisplay() {
        const overlay = ensureBlurOverlay();
        overlay.classList.add('visible');
        display.classList.add('channels-display-overlay-active');
    }

    function hideBlurInDisplay() {
        if (!_channelsBlurOverlay) return;
        _channelsBlurOverlay.classList.remove('visible');
        display.classList.remove('channels-display-overlay-active');
    }

    const primaryBtn = document.getElementById('channel-confirm-primary');
    const cancelBtn = document.getElementById('channel-confirm-cancel');
    const closeBtn = document.getElementById('channel-confirm-close');
    const confirmTitle = document.getElementById('channel-confirm-title');
    const confirmBody = document.getElementById('channel-confirm-body');

    const agentId = (typeof AGENT_ID !== 'undefined' && AGENT_ID) ? AGENT_ID : '';

    function ensurePopoverItems() {
        const itemsContainer = popover.querySelector('.items');
        if (!itemsContainer) return;

        itemsContainer.innerHTML = '';
        ALLOWED.forEach(ch => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'ch-item';
            btn.dataset.channel = ch;
            
            const img = document.createElement('img');
            img.src = mapIcon[ch] || '';
            img.alt = mapLabel[ch] || ch;
            img.className = 'ch-item__img';
            btn.appendChild(img);
            btn.setAttribute('aria-label', mapLabel[ch] || ch);
            btn.title = mapLabel[ch] || ch;
            btn.addEventListener('click', (e)=> {
                e.preventDefault();
                openConfirm('add', ch);
            });
            itemsContainer.appendChild(btn);
        });
    }
    ensurePopoverItems();

    function showPopoverNear(el) {
        if (popover.parentElement !== display) display.appendChild(popover);

        showBlurInDisplay();

        popover.style.display = 'block';
        popover.style.willChange = 'transform, opacity';
        popover.style.transformOrigin = 'top';
        popover.style.transform = 'scaleY(0)';
        popover.style.opacity = '0';
        popover.classList.remove('visible');

        const rect = el.getBoundingClientRect();
        const parentRect = display.getBoundingClientRect();
        const left = rect.left - parentRect.left;
        const top = rect.bottom - parentRect.top + 6;

        popover.style.left = Math.round(left) + 'px';
        popover.style.top = Math.round(top) + 'px';
        popover.style.minWidth = el.offsetWidth + 'px';
        popover.style.zIndex = 10002;

        void popover.offsetHeight;

        popover.style.transition = 'transform 160ms cubic-bezier(.2,.9,.2,1), opacity 120ms ease';

        requestAnimationFrame(() => {
            popover.style.transform = 'scaleY(1)';
            popover.style.opacity = '1';
        });
    }

    function hidePopover() {
        popover.style.transform = 'scaleY(0)';
        popover.style.opacity = '0';

        hideBlurInDisplay();

        const onEnd = (ev) => {
            if (ev.target === popover) {
            popover.style.display = 'none';
            popover.removeEventListener('transitionend', onEnd);
            }
        };
        popover.addEventListener('transitionend', onEnd);
    }


    function hidePopover() {
        popover.style.transform = 'scaleY(0)';
        popover.style.opacity = '0';

        const onEnd = (ev) => {
            if (ev.target === popover) {
            popover.style.display = 'none';
            popover.removeEventListener('transitionend', onEnd);
            }
        };
        popover.addEventListener('transitionend', onEnd);
    }

    function collectCurrentChannels() {
        const badges = display.querySelectorAll('.channel-badge');
        const vals = [];
        badges.forEach(b => {
            const ch = (b.dataset.channel || '').toLowerCase();
            if (ch) vals.push(ch);
        });
        return vals;
    }

    function updateDisplay(channelsArr) {
        const container = document.createElement('div');
        container.className = 'channels-list';

        const editClone = editBtn.cloneNode(true);
        editClone.removeAttribute('id');
        editClone.classList.add('edit-ch-btn-clone');
        editClone.onclick = null;
        editClone.addEventListener('click', (e)=> {
            e.preventDefault();
            e.stopPropagation();
            showPopoverNear(editClone);
        });
        container.appendChild(editClone);

        channelsArr.forEach(ch => {
            const existing = display.querySelector('.channel-badge[data-channel="' + ch + '"]');

            if (existing) {
                const cloned = existing.cloneNode(true);
                if (cloned.id) cloned.removeAttribute('id');
                
                cloned.addEventListener('click', () => openConfirm('delete', ch));
                container.appendChild(cloned);
            } else {
                const span = document.createElement('span');
                span.className = 'channel-badge';
                span.dataset.channel = ch;
                span.tabIndex = 0;

                const img = document.createElement('img');
                img.className = 'channel-badge__img';
                img.src = mapCardIcon[ch] || '';
                img.alt = mapLabel[ch] || ch;
                span.appendChild(img);

                span.addEventListener('click', () => openConfirm('delete', ch));
                container.appendChild(span);
            }
        });
        display.innerHTML = '';
        display.appendChild(container);
    }

    let pending = { mode: null, channel: null };
    function openConfirm(mode, channel) {
        pending.mode = mode;
        pending.channel = channel;
        if (mode === 'add') {
            confirmTitle.textContent = 'Добавить канал';
            confirmBody.textContent = 'Добавить канал «' + (mapLabel[channel] || channel) + '»?';
            primaryBtn.textContent = 'Добавить';
        } else {
            confirmTitle.textContent = 'Удалить канал';
            confirmBody.textContent = 'Удалить канал «' + (mapLabel[channel] || channel) + '»?';
            primaryBtn.textContent = 'Удалить';
        }
        confirmModal.style.display = 'flex';
        hidePopover();
    }

    function closeConfirm(){
        pending.mode = null; pending.channel = null;
        confirmModal.style.display = 'none';
    }

    async function persistChannels(arr) {
        if (!agentId) {
            showNotification('Agent ID отсутствует, невозможно сохранить.');
            return false;
        }
        try {
            const resp = await fetch('/business/agent/' + encodeURIComponent(agentId) + '/channels', {
                method: 'POST',
                credentials: 'same-origin',
                headers: {'Content-Type': 'application/json','X-Requested-With': 'XMLHttpRequest','Accept': 'application/json'},
                body: JSON.stringify({ channels: arr })
            });
            let data = null;
            try { data = await resp.json(); } catch(e){ data = null; }
            if (!resp.ok) {
                console.error('persistChannels failed', resp.status, data);
                showNotification('Ошибка сервера при сохранении каналов');
                return false;
            }
            if (data && data.ok) {
                try { localStorage.setItem('agent_channels_update', JSON.stringify({ agent_id: agentId, channels: data.agent_channels || [], ts: Date.now() })); } catch(e) {}
                showNotification('Каналы обновлены');
                return data.agent_channels || arr;
            } else {
                showNotification('Не удалось сохранить каналы (ответ сервера)');
                return false;
            }
        } catch(err){
            console.error('persistChannels network error', err);
            showNotification('Ошибка сети при сохранении каналов');
            return false;
        }
    }

    primaryBtn.addEventListener('click', async (e) => {
        e.preventDefault();
        if (!pending.mode || !pending.channel) return;

        const current = collectCurrentChannels();
        if (pending.mode === 'add') {
            if (current.includes(pending.channel)) {
                showNotification('Канал уже добавлен');
                closeConfirm();
                return;
            }
            const newArr = [...current, pending.channel];
            const res = await persistChannels(newArr);
            if (res) updateDisplay(res);
        } else {
            const newArr = current.filter(c => c !== pending.channel);
            const res = await persistChannels(newArr);
            if (res !== false) updateDisplay(res);
        }
        closeConfirm();
    });

    cancelBtn.addEventListener('click', (e) => { e.preventDefault(); closeConfirm(); });
    closeBtn.addEventListener('click', (e) => { e.preventDefault(); closeConfirm(); });

    document.addEventListener('click', (ev) => {
        const isInsidePopover = popover.contains(ev.target);
        const isEditBtn = !!(ev.target.closest('#edit-channels-btn') || ev.target.closest('.edit-ch-btn-clone'));
        if (!isInsidePopover && !isEditBtn) hidePopover();
    });

    editBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        showPopoverNear(editBtn);
    });

    function initBadges() {
        const badges = display.querySelectorAll('.channel-badge');
        badges.forEach(b=>{
            b.addEventListener('click', ()=> openConfirm('delete', b.dataset.channel));
        });
    }
    initBadges();

    (function ensureDisplayConsistent() {
        const badgeNodes = display.querySelectorAll('.channel-badge');
        if (badgeNodes.length > 0) {
            const arr = collectCurrentChannels();
            updateDisplay(arr);
        } else {
            const btn = display.querySelector('#edit-channels-btn');
            if (btn) btn.addEventListener('click', (e) => { e.preventDefault(); showPopoverNear(btn); });
        }
    })();
})();
