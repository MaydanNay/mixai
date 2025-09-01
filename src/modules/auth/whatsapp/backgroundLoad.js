const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function asyncPool(limit, array, iteratorFn) {
    let i = 0;
    const results = [];
    const executing = [];

    const enqueue = () => {
        if (i === array.length) return Promise.resolve();
        const item = array[i++];
        const p = Promise.resolve().then(() => iteratorFn(item));
        results.push(p);

        const e = p.then(() => {
            const idx = executing.indexOf(e);
            if (idx >= 0) executing.splice(idx, 1);
        }).catch(() => {
            const idx = executing.indexOf(e);
            if (idx >= 0) executing.splice(idx, 1);
        });

        executing.push(e);
        let r = Promise.resolve();
        if (executing.length >= limit) r = Promise.race(executing);
        return r.then(() => enqueue());
    };

    return enqueue().then(() => Promise.all(results));
}


async function ensureClientApiReady(client, logger, timeoutMs = 10000, userId = '?') {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
        try {
            if (client && typeof client.getChats === 'function') return true;
            if (client && client.info && client.info.wid) return true;
            if (client && client.pupPage) {
                try {
                    const hasStore = await client.pupPage.evaluate(() => !!(window && (window.Store || window.WAPI))).catch(()=>false);
                    if (hasStore) return true;
                } catch (err) {
                    logger && logger.warn(`[${userId}] ensureClientApiReady: pupPage.evaluate error: ${String(err)}`);
                }
            }
        } catch (_) {}
        await sleep(500);
    }

    try {
        if (client && client.pupPage) {
            try {
                const url = await client.pupPage.url().catch(()=>'<no-url>');
                logger && logger.warn(`[${userId}] ensureClientApiReady: pupPage url: ${url}`);
            } catch(_) {}
        }
    } catch(_) {}
    logger && logger.warn(`[${userId}] ensureClientApiReady: timeout waiting for client API`);
    return false;
}



// Фоновая задача: сохраняем сессию и загружаем профиль/контакты/чаты/историю
async function backgroundLoad(state, client, userId, helpers = {}) {
    const logger = helpers.logger || console;
    const tryPostWithRetry = helpers.tryPostWithRetry || (async () => { throw new Error('tryPostWithRetry not provided'); });

    if (state.destroyed || state._backgroundDone) return;

    try {
        // ПРОФИЛЬ
        if (!state._profilePosted) {
            const rawWid = client && client.info && client.info.wid ? client.info.wid : null;
            const wid = rawWid && (rawWid._serialized || rawWid.id || String(rawWid)) || null;
            if (!wid) {
                logger.warn(`[${userId}] backgroundLoad: no wid (skipping profile step, continuing with contacts/chats)`);
            } else {
                const phone = wid.split('@')[0] || null;
                const name = client?.info?.pushname || null;

                let isBusiness = false, avatarUrl = null;
                try {
                    const me = await client.getContactById(wid);
                    isBusiness = !!(me && me.isBusiness);
                    avatarUrl = await client.getProfilePicUrl(wid);
                } catch (_) {}

                if (phone) {
                    await tryPostWithRetry(userId, `/wa/profile/${userId}`, {
                        phone, name, isBusiness, avatarUrl, rawInfo: client.info, timestamp: Date.now()
                    }).then(() => { state._profilePosted = true;
                    }).catch(e => logger.warn(`[${userId}] /wa/profile failed: ${(e && e.message) || String(e)}`));
                } else {
                    logger.warn(`[${userId}] backgroundLoad: skip /wa/profile: phone is null`);
                }
            }
        }

        if (state.destroyed) return;

        // КОНТАКТЫ
        try {
            if (!client.info || !client.info.wid) {
                logger && logger.warn(`[${userId}] client not authenticated yet, skipping contacts/chats`);
            } else {
                const contacts = await client.getContacts();
                const simple = [];
                const seen = new Set();
                for (const c of contacts || []) {
                    if (!c?.id) continue;
                    if (String(c.id._serialized).endsWith('@g.us')) continue;
                    const raw = c.id.user;
                    if (!raw) continue;
                    const norm = String(raw).replace(/\D/g,'');
                    if (seen.has(norm)) continue;
                    seen.add(norm);

                    let avatar = null;
                    try { 
                        avatar = await client.getProfilePicUrl(c.id._serialized); 
                    } catch(_) { 
                        avatar = null; 
                    }

                    simple.push({
                        id: c.id._serialized, 
                        phone: norm, 
                        raw_phone: raw,
                        name: c.pushname || c.shortName || null,
                        isBusiness: !!c.isBusiness, 
                        avatarUrl: avatar, 
                        raw: c
                    });
                }
                if (simple.length) {
                    await tryPostWithRetry(userId, `/wa/contacts/${userId}`, { contacts: simple, timestamp: Date.now() })
                        .catch(e => logger.warn(`[${userId}] /wa/contacts final failure: ${(e && e.message) || String(e)}`));
                }
            }
        } catch (e) {
            logger.warn(`[${userId}] contacts load failed: ${(e && e.message) || String(e)}`);
        }

        if (state.destroyed) return;

        // ЧАТЫ + ЛЁГКАЯ ИСТОРИЯ
        try {
            const ok = await ensureClientApiReady(client, logger, 10000, userId);
            if (!ok) {
                logger.warn(`[${userId}] skip chats/history: client API not ready (getChats missing)`);
            } else {
                if (typeof client.getChats !== 'function') {
                    logger.warn(`[${userId}] client.getChats is not a function, skipping chats`);
                } else {
                    if (!client.info || !client.info.wid) {
                        logger && logger.warn(`[${userId}] client not authenticated yet, skipping contacts/chats`);
                    } else {
                        const chats = await client.getChats();
                        if (!Array.isArray(chats)) {
                            logger && logger.warn(`[${userId}] getChats returned non-array`);
                            return;
                        }
                        const chatList = [];
                        const seen = new Set();
                        const interesting = chats.filter(c => c.unreadCount > 0 || c.lastMessage);

                        for (const ch of interesting || []) {
                            if (!ch?.id) continue;
                            const threadId = ch.id._serialized;
                            const isGroup = !!ch.isGroup;
                            const phoneKey = isGroup ? threadId : (ch.contact?.id?.user || threadId.split('@')[0]);
                            if (seen.has(phoneKey)) continue;
                            seen.add(phoneKey);

                            chatList.push({
                                threadId, isGroup,
                                name: ch.name || ch.contact?.pushname || ch.contact?.shortName || ch.formattedTitle || null,
                                phone: (!isGroup && ch.contact?.id?.user) ? ch.contact.id.user : null,
                                lastMessage: ch.lastMessage ? { body: ch.lastMessage.body, timestamp: ch.lastMessage.timestamp } : null,
                                unreadCount: ch.unreadCount || 0
                            });
                        }

                        if (chatList.length) {
                            await tryPostWithRetry(userId, `/wa/chats/${userId}`, { chats: chatList, timestamp: Date.now() })
                                .catch(e => logger.warn(`[${userId}] /wa/chats failed: ${(e && e.message) || String(e)}`));
                        }

                        const HISTORY_LIMIT_PER_CHAT = 50;
                        const MAX_CHATS = 20;
                        const CONCURRENCY = 4;
                        const toProcess = chatList.slice(0, MAX_CHATS);
                        if (toProcess.length === 0) return;

                        await asyncPool(CONCURRENCY, toProcess, async (ch) => {
                            if (state.destroyed) return;

                            try {
                                const chatObj = await client.getChatById(ch.threadId);
                                if (!chatObj) return;
                                const msgs = await chatObj.fetchMessages({ limit: HISTORY_LIMIT_PER_CHAT });
                                const out = [];
                                const seenMsg = new Set();
                                for (const m of msgs || []) {
                                    const mid = m.id ? (m.id._serialized || null) : null;
                                    if (mid && seenMsg.has(mid)) continue;
                                    if (mid) seenMsg.add(mid);
                                    out.push({
                                        id: mid,
                                        from: m.from || null,
                                        author: m.author || null,
                                        body: m.body || null,
                                        timestamp: m.timestamp || null,
                                        isFromMe: !!m.fromMe,
                                        hasMedia: !!m.hasMedia
                                    });
                                }
                                if (out.length) {
                                    await tryPostWithRetry(userId, `/wa/history/${userId}`, {
                                        threadId: ch.threadId,
                                        customer_id: ch.phone || ch.threadId,
                                        messages: out,
                                        timestamp: Date.now()
                                    }).catch(e => logger && logger.warn(`[${userId}] /wa/history for ${ch.threadId} failed: ${(e && e.message) || String(e)}`));
                                }
                            } catch (e) {
                                logger.warn(`[${userId}] fetch history failed for ${ch.threadId}: ${(e && e.message) || String(e)}`);
                            }
                        });
                    }
                }
            }
        } catch (e) {
            logger.warn(`[${userId}] chats/history load failed: ${(e && e.message) || String(e)}`);
        }
    } catch (e) {
        logger.warn(`[${userId}] backgroundLoad top-level error: ${(e && e.message) || String(e)}`);
    } finally {
        state._backgroundDone = true;
    }
}

module.exports = { backgroundLoad };