
// Фоновая задача: сохраняем сессию и загружаем профиль/контакты/чаты/историю
async function backgroundLoad(state, client, userId, helpers = {}) {
    const logger = helpers.logger || console;
    const tryPostWithRetry = helpers.tryPostWithRetry || (async () => { throw new Error('tryPostWithRetry not provided'); });

    if (state.destroyed || state._backgroundDone) return;

    try {
        // ПРОФИЛЬ
        if (!state._profilePosted) {
            const wid = client?.info?.wid?._serialized;
            if (!wid) {
                logger.warn(`[${userId}] backgroundLoad: no wid (skipping profile step, continuing with contacts/chats)`);
            } else {
                const phone = wid.split('@')[0] || null;
                const name = client?.info?.pushname || null;

                let isBusiness = false, avatarUrl = null;
                try {
                    const me = await client.getContactById(wid).catch(() => null);
                    isBusiness = !!(me && me.isBusiness);
                    avatarUrl = await client.getProfilePicUrl(wid).catch(() => null);
                } catch (_) {}

                if (phone) {
                    await tryPostWithRetry(userId, `/wa/profile/${userId}`, {
                        phone, name, isBusiness, avatarUrl, rawInfo: client.info, timestamp: Date.now()
                    }).then(() => { state._profilePosted = true;
                    }).catch(e => logger.warn(`[${userId}] /wa/profile failed: ${e.message}`));
                } else {
                    logger.warn(`[${userId}] backgroundLoad: skip /wa/profile: phone is null`);
                }
            }
        }

        if (state.destroyed) return;

        // КОНТАКТЫ
        try {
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
                    avatar = await client.getProfilePicUrl(c.id._serialized).catch(() => null); 
                } catch(_) {}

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
                    .catch(e => logger.warn(`[${userId}] /wa/contacts final failure: ${e.message}`));
            }
        } catch (e) {
            logger.warn(`[${userId}] contacts load failed: ${e.message}`);
        }

        if (state.destroyed) return;

        // ЧАТЫ + ЛЁГКАЯ ИСТОРИЯ
        try {
            const chats = await client.getChats();
            const chatList = [];
            const seen = new Set();

            for (const ch of chats || []) {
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
                    .catch(e => logger.warn(`[${userId}] /wa/chats failed: ${e.message}`));
            }

            const HISTORY_LIMIT_PER_CHAT = 50;
            for (const ch of chatList.slice(0, 20)) {
                if (state.destroyed) break;
                try {
                    const chatObj = await client.getChatById(ch.threadId);
                    if (!chatObj) continue;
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
                        }).catch(e => logger.warn(`[${userId}] /wa/history for ${ch.threadId} failed: ${e.message}`));
                    }
                } catch (e) {
                    logger.warn(`[${userId}] fetch history failed for ${ch.threadId}: ${e.message}`);
                }
            }
        } catch (e) {
            logger.warn(`[${userId}] chats/history load failed: ${e.message}`);
        }
    } catch (e) {
        logger.warn(`[${userId}] backgroundLoad top-level error: ${e.message}`);
    } finally {
        state._backgroundDone = true;
    }
}

module.exports = { backgroundLoad };












// // Фоновая задача: сохраняем сессию и загружаем профиль/контакты/чаты/историю
// async function backgroundLoad(state, client, userId) {
//      if (state.destroyed || state._backgroundDone) return;

//      try {
//           // ПРОФИЛЬ
//           if (!state._profilePosted) {
//                const wid = client?.info?.wid?._serialized;
//                if (!wid) {
//                     logger.warn(`[${userId}] backgroundLoad: no wid (skipping profile step, continuing with contacts/chats)`);
//                } else {
//                     // существующий код по извлечению phone/name и посту профиля
//                     const phone = wid.split('@')[0] || null;
//                     const name = client?.info?.pushname || null;

//                     let isBusiness = false, avatarUrl = null;
//                     try {
//                          const me = await client.getContactById(wid).catch(()=>null);
//                          isBusiness = !!(me && me.isBusiness);
//                          avatarUrl = await client.getProfilePicUrl(wid).catch(()=>null);
//                     } catch (_) {}

//                     if (phone) {
//                          await tryPostWithRetry(userId, `/wa/profile/${userId}`, {
//                               phone, name, isBusiness, avatarUrl, rawInfo: client.info, timestamp: Date.now()
//                          }).then(() => { state._profilePosted = true;
//                          }).catch(e => logger.warn(`[${userId}] /wa/profile failed: ${e.message}`));
//                     } else {
//                          logger.warn(`[${userId}] backgroundLoad: skip /wa/profile: phone is null`);
//                     }
//                }
//           }

//           if (state.destroyed) return;

//           // КОНТАКТЫ
//           try {
//                const contacts = await client.getContacts();
//                const simple = [];
//                const seen = new Set();
//                for (const c of contacts || []) {
//                if (!c?.id) continue;
//                if (String(c.id._serialized).endsWith('@g.us')) continue;
//                const raw = c.id.user;
//                if (!raw) continue;
//                const norm = String(raw).replace(/\D/g,'');
//                if (seen.has(norm)) continue;
//                seen.add(norm);
//                let avatar = null;
//                try { avatar = await client.getProfilePicUrl(c.id._serialized).catch(()=>null); } catch(_) {}
//                simple.push({
//                     id: c.id._serialized, phone: norm, raw_phone: raw,
//                     name: c.pushname || c.shortName || null,
//                     isBusiness: !!c.isBusiness, avatarUrl: avatar, raw: c
//                });
//                }
//                if (simple.length) {
//                await tryPostWithRetry(userId, `/wa/contacts/${userId}`, { contacts: simple, timestamp: Date.now() })
//                     .catch(e => logger.warn(`[${userId}] /wa/contacts final failure: ${e.message}`));
//                }
//           } catch (e) {
//                logger.warn(`[${userId}] contacts load failed: ${e.message}`);
//           }

//           if (state.destroyed) return;

//           // ЧАТЫ + ЛЁГКАЯ ИСТОРИЯ
//           try {
//                const chats = await client.getChats();
//                const chatList = [];
//                const seen = new Set();

//                for (const ch of chats || []) {
//                if (!ch?.id) continue;
//                const threadId = ch.id._serialized;
//                const isGroup = !!ch.isGroup;
//                const phoneKey = isGroup ? threadId : (ch.contact?.id?.user || threadId.split('@')[0]);
//                if (seen.has(phoneKey)) continue;
//                seen.add(phoneKey);
//                chatList.push({
//                     threadId, isGroup,
//                     name: ch.name || ch.contact?.pushname || ch.contact?.shortName || ch.formattedTitle || null,
//                     phone: (!isGroup && ch.contact?.id?.user) ? ch.contact.id.user : null,
//                     lastMessage: ch.lastMessage ? { body: ch.lastMessage.body, timestamp: ch.lastMessage.timestamp } : null,
//                     unreadCount: ch.unreadCount || 0
//                });
//                }

//                if (chatList.length) {
//                await tryPostWithRetry(userId, `/wa/chats/${userId}`, { chats: chatList, timestamp: Date.now() })
//                     .catch(e => logger.warn(`[${userId}] /wa/chats failed: ${e.message}`));
//                }

//                const HISTORY_LIMIT_PER_CHAT = 50;
//                for (const ch of chatList.slice(0, 20)) {
//                if (state.destroyed) break;
//                try {
//                     const chatObj = await client.getChatById(ch.threadId);
//                     if (!chatObj) continue;
//                     const msgs = await chatObj.fetchMessages({ limit: HISTORY_LIMIT_PER_CHAT });
//                     const out = [];
//                     const seenMsg = new Set();
//                     for (const m of msgs || []) {
//                     const mid = m.id ? (m.id._serialized || null) : null;
//                     if (mid && seenMsg.has(mid)) continue;
//                     if (mid) seenMsg.add(mid);
//                     out.push({
//                     id: mid, from: m.from || null, author: m.author || null,
//                     body: m.body || null, timestamp: m.timestamp || null,
//                     isFromMe: !!m.fromMe, hasMedia: !!m.hasMedia
//                     });
//                     }
//                     if (out.length) {
//                     await tryPostWithRetry(userId, `/wa/history/${userId}`, {
//                     threadId: ch.threadId, customer_id: ch.phone || ch.threadId,
//                     messages: out, timestamp: Date.now()
//                     }).catch(e => logger.warn(`[${userId}] /wa/history for ${ch.threadId} failed: ${e.message}`));
//                     }
//                } catch (e) {
//                     logger.warn(`[${userId}] fetch history failed for ${ch.threadId}: ${e.message}`);
//                }
//                }
//           } catch (e) {
//                logger.warn(`[${userId}] chats/history load failed: ${e.message}`);
//           }
//      } catch (e) {
//           logger.warn(`[${userId}] backgroundLoad top-level error: ${e.message}`);
//      } finally {
//           state._backgroundDone = true;
//      }
// }