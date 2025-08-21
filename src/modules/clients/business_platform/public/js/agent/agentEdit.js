(() => {
    console.log("DEBUG agentEdit init:",
        "AGENT_ID=", window.AGENT_ID,
        "AGENT_NAME=", window.AGENT_NAME,
        "AGENT_ROLE_KEY=", window.AGENT_ROLE_KEY,
        "AGENT_STYLE_VAL=", window.AGENT_STYLE_VAL
    );

    console.log("DOM refs:",
        "nameInput=", document.getElementById('agent_name'),
        "botTypeHidden=", document.getElementById('bot_type'),
        "botStyleHidden=", document.getElementById('bot_style'),
        "editBtn=", document.getElementById('edit-agent-btn')
    );

    const modal = document.getElementById('agent-edit-modal');
    const openBtn = document.getElementById('edit-agent-btn');
    const closeX = document.getElementById('agent-edit-close');
    const cancelBtn = document.getElementById('agent-edit-cancel');
    const form = document.getElementById('agent-edit-form');
    const msg = document.getElementById('agent-edit-msg');

    const nameInput = document.getElementById('agent_name');
    const botTypeHidden = document.getElementById('bot_type');
    const botTypeBtn = document.getElementById('bot_type_btn');
    const botTypeList = document.getElementById('bot_type_list');
    const botStyleHidden = document.getElementById('bot_style');
    const botStyleBtn = document.getElementById('bot_style_btn');
    const botStyleList = document.getElementById('bot_style_list');

    const ROLE_LABELS = {
        consultant: 'AI-консультант',
        salesperson: 'AI-продавец',
        recruiter: 'AI-рекрутер'
    };
    const STYLE_LABELS = {
        nonformal: 'Не формальный (на ты)',
        formal: 'Формальный (на вы)',
        personal: 'Персональный (как клиент)'
    };

    function setBotTypeUI(val) {
        botTypeHidden.value = val || '';
        const label = ROLE_LABELS[val] || (val || 'Выберите тип AI-агента');
        botTypeBtn.querySelector('.btn-text-type').textContent = label;
    }

    function setBotStyleUI(val) {
        botStyleHidden.value = val || '';
        const label = STYLE_LABELS[val] || (val || 'Стиль общения');
        botStyleBtn.querySelector('.btn-text').textContent = label;
    }

    // Инициализация: подставляем значения из server variables (AGENT_*)
    function openModal() {
        nameInput.value = (window.AGENT_NAME || '') ;
        const initialRole = (typeof window.AGENT_ROLE_KEY !== 'undefined' && window.AGENT_ROLE_KEY && window.AGENT_ROLE_KEY !== 'None')
            ? window.AGENT_ROLE_KEY
            : (botTypeHidden.value || '');

        setBotTypeUI(initialRole);
        const initialStyle = (window.AGENT_STYLE_VAL && window.AGENT_STYLE_VAL !== 'None') ? window.AGENT_STYLE_VAL : (botStyleHidden.value || '');
        let styleKey = initialStyle;
        if (!STYLE_LABELS[initialStyle]) {
        for (const k of Object.keys(STYLE_LABELS)) {
            if (STYLE_LABELS[k] === initialStyle) { styleKey = k; break; }
        }
        }
        setBotStyleUI(styleKey);
        msg.textContent = '';
        modal.style.display = 'block';
    }

    function closeModal() { modal.style.display = 'none'; }

    // открыть/закрыть
    openBtn?.addEventListener('click', (e) => { e.preventDefault(); openModal(); });
    closeX?.addEventListener('click', closeModal);
    cancelBtn?.addEventListener('click', closeModal);
    window.addEventListener('keydown', (e)=> { if(e.key === 'Escape') closeModal(); });

    // логика дропдаунов (клик по пункту)
    botTypeList?.addEventListener('click', (ev) => {
        const li = ev.target.closest && ev.target.closest('li');
        if (!li) return;
        const v = li.getAttribute('data-value');
        setBotTypeUI(v);
    });

    botStyleList?.addEventListener('click', (ev) => {
        const li = ev.target.closest && ev.target.closest('li');
        if (!li) return;
        const v = li.getAttribute('data-value');
        setBotStyleUI(v);
    });

    // открытие/закрытие списков (простая реализация)
    botTypeBtn?.addEventListener('click', (e) => {
        botTypeList.style.display = botTypeList.style.display === 'block' ? 'none' : 'block';
    });
    botStyleBtn?.addEventListener('click', (e) => {
        botStyleList.style.display = botStyleList.style.display === 'block' ? 'none' : 'block';
    });

    // клик вне - закрываем списки
    document.addEventListener('click', (e) => {
        if (!botTypeBtn.contains(e.target)) botTypeList.style.display = 'none';
        if (!botStyleBtn.contains(e.target)) botStyleList.style.display = 'none';
    });

    // submit
    form?.addEventListener('submit', async (e) => {
        e.preventDefault();
        msg.style.color = 'var(--muted)';
        msg.textContent = 'Сохраняем...';

        const payload = {
            agent_name: nameInput.value.trim(),
            agent_role_key: botTypeHidden.value || '',
            agent_style: botStyleHidden.value || ''
        };

        try {
            const resp = await fetch(`/business/agent/${encodeURIComponent(window.AGENT_ID)}/edit`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
                credentials: 'same-origin'
            });
            const data = await resp.json();
            if (!resp.ok || !data?.ok) {
                msg.style.color = 'crimson';
                msg.textContent = data?.error || 'Ошибка сохранения';
                return;
            }

            // Обновляем DOM: имя, тип, стиль
            if (data.agent) {
                document.querySelector('h2').textContent = data.agent.agent_name;
                document.querySelectorAll('.tariff-field').forEach(f => {
                const label = f.querySelector('.tariff-label')?.textContent?.trim();
                if (label === 'Тип') {
                    f.querySelector('.tariff-value').textContent = data.agent.agent_role || ROLE_LABELS[botTypeHidden.value] || '';
                }
                if (label === 'Стиль общения') {
                    f.querySelector('.tariff-value').textContent = STYLE_LABELS[botStyleHidden.value] || data.agent.agent_style || '-';
                }
                });
            }
            msg.style.color = 'green';
            msg.textContent = 'Сохранено';
            setTimeout(closeModal, 600);
        } catch (err) {
            console.error(err);
            msg.style.color = 'crimson';
            msg.textContent = 'Ошибка сети';
        }
    });
})();
