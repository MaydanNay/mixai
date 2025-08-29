const path = require('path');

function defaultLogger() {
    return {
        info: () => {},
        warn: () => {},
        error: () => {}
    };
}

function sanitizeIdPart(id) {
    if (!id) return String(Date.now());
    return String(id).replace(/[^a-zA-Z0-9-_]/g, '_');
}

function detectExtFromFilename(filename) {
    if (!filename) return null;
    const ext = path.extname(filename).replace(/^[.]/, '');
    return ext || null;
}

function detectExtFromMimetype(mimetype) {
    if (!mimetype || typeof mimetype !== 'string') return null;
    const parts = mimetype.split('/');
    if (parts.length < 2) return null;
    return parts[1].split('+')[0] || null;
}

function looksLikeFilenameFromBody(body) {
    if (!body || typeof body !== 'string') return null;
    const b = body.trim();
    if (/\.[a-zA-Z0-9]{1,6}$/.test(b) && b.length < 200) return b.replace(/^['"]|['"]$/g, '');
    return null;
}

module.exports.createWaMessageHandler = function createWaMessageHandler(opts = {}) {
    const uploadMediaToBackend = opts.uploadMediaToBackend;
    const tryPostWithRetry = opts.tryPostWithRetry;
    const logger = opts.logger || defaultLogger();
    const UPLOAD_THRESHOLD = typeof opts.UPLOAD_THRESHOLD === 'number' ? opts.UPLOAD_THRESHOLD : (2 * 1024 * 1024);

    if (!tryPostWithRetry) throw new Error('tryPostWithRetry is required');

    async function buildMediaPayload(userId, msg, media) {
        if (!media || !media.data) return null;

        let originalFilename = media.filename || null;
        let ext = detectExtFromFilename(originalFilename) || null;

        if (!ext) {
            const maybeFromBody = looksLikeFilenameFromBody(msg.body);
            if (maybeFromBody) {
                originalFilename = maybeFromBody;
                ext = detectExtFromFilename(originalFilename) || null;
            }
        }
        if (!ext && media.mimetype) {
            ext = detectExtFromMimetype(media.mimetype) || 'bin';
        }

        const idPart = (msg.id && (msg.id._serialized || msg.id.id)) ? sanitizeIdPart(msg.id._serialized || msg.id.id) : String(Date.now());
        const generatedFilename = `${Date.now()}-${idPart}.${ext || 'bin'}`;
        // const bytes = Buffer.byteLength(media.data, 'base64');
        const bytes = Buffer.from(media.data, 'base64').length;
        if (bytes > UPLOAD_THRESHOLD && uploadMediaToBackend) {
            try {
                const uploaded = await uploadMediaToBackend(userId, generatedFilename, media.data);
                if (uploaded && uploaded.url) {
                    return {
                        mimetype: media.mimetype,
                        filename: generatedFilename,
                        url: uploaded.url,
                        original_filename: uploaded.name || originalFilename || media.filename || generatedFilename,
                    };
                }
            } catch (e) {
                logger && logger.warn(`[${userId}] uploadMediaToBackend failed`, { error: e && (e.message || e) });
            }
        }

        return {
            mimetype: media.mimetype,
            filename: generatedFilename,
            data: media.data,
            original_filename: originalFilename || media.filename || generatedFilename
        };
    }

    async function safeGetContact(msg) {
        try {
            return await msg.getContact();
        } catch (e) {
            return null;
        }
    }

    async function buildRawPreview(msg) {
        try {
            return {
                id: msg.id ? (msg.id._serialized || null) : null,
                from: msg.from || null,
                to: msg.to || null,
                author: msg.author || null,
                type: msg.type || null,
                hasMedia: !!msg.hasMedia,
                fromMe: !!msg.fromMe
            };
        } catch (e) {
            return { note: 'raw preview failed' };
        }
    }

    async function handleWaMessage(state, userId, msg, outgoing = false) {
        try {
            if (!msg) return;
            if (!msg.body && !msg.hasMedia) return;

            const contact = await safeGetContact(msg);

            let mediaPayload = null;
            if (msg.hasMedia) {
                try {
                    const media = await msg.downloadMedia();
                    if (media && media.data) {
                        mediaPayload = await buildMediaPayload(userId, msg, media);
                    }
                } catch (e) {
                    logger && logger.warn(`[${userId}] media download failed`, { error: e && (e.message || e) });
                }
            }

            // compute payloadBody and avoid file-name-as-caption
            let payloadBody = msg.body || null;
            if (msg.hasMedia && payloadBody && typeof payloadBody === 'string') {
                const maybeFilename = looksLikeFilenameFromBody(payloadBody);
                    if (maybeFilename) {
                    const orig = (mediaPayload && (mediaPayload.original_filename || mediaPayload.filename)) || null;
                    if (orig && (maybeFilename === orig || maybeFilename === `"${orig}"` || maybeFilename === `'${orig}'`)) {
                        payloadBody = null;
                    }
                }
            }

            const raw_preview = await buildRawPreview(msg);

            const phone = contact ? contact.id?.user : null;
            const name = contact ? (contact.pushname || contact.shortName) : null;

            const payload = {
                id: msg.id ? (msg.id._serialized || null) : null,
                from: msg.from || null,
                to: msg.to || null,
                phone: phone,
                name: name,
                author: msg.author || null,
                type: msg.type || null,
                body: payloadBody,
                hasMedia: !!msg.hasMedia,
                media: mediaPayload,
                timestamp: msg.timestamp || Math.floor(Date.now() / 1000),
                isGroup: msg.from && String(msg.from).endsWith('@g.us'),
                isFromMe: !!msg.fromMe || !!outgoing,
                raw: raw_preview
            };
            await tryPostWithRetry(userId, `/wa/message/${userId}`, payload);

            return payload;
        } catch (e) {
            logger && logger.error('[handleWaMessage] top-level error', { error: e && (e.stack || e) });
            throw e;
        }
    }

    return handleWaMessage;
};






















          // client.on('message', async msg => {
          //      if (!msg.body && !msg.hasMedia) return;
          //      logger.info(`[${msg.from}] Новое сообщение: ${msg.body}`);

          //      try {
          //           const contact = await msg.getContact().catch(() => null);
          //           let ext = null;
          //           let mediaPayload = null;
          //           let originalFilename = null;

          //           if (msg.hasMedia) {
          //                try {
          //                     const media = await msg.downloadMedia();
          //                     if (media && media.data) {
          //                          if (media && media.filename) {
          //                               originalFilename = media.filename;
          //                               ext = path.extname(media.filename).replace(/^\./, '');
          //                          }
          //                          if (!ext && msg.body && typeof msg.body === 'string') {
          //                               const b = msg.body.trim();
          //                               if (/\.[a-zA-Z0-9]{1,6}$/.test(b) && b.length < 200) {
          //                                    originalFilename = b.replace(/^["']|["']$/g, '');
          //                                    ext = (path.extname(originalFilename) || '').replace(/^\./, '') || null;
          //                               }
          //                          }
          //                          if (!ext && media && media.mimetype) {
          //                               ext = (media.mimetype.split('/')[1] || '').split('+')[0] || 'bin';
          //                          }

          //                          // 🎤 определяем расширение для аудио
          //                          if (media.mimetype && media.mimetype.startsWith('audio/')) {
          //                               if (msg.type === 'ptt') {
          //                                    ext = 'ogg';
          //                               } else {
          //                                    ext = media.mimetype.split('/')[1] || 'mp3';
          //                               }
          //                          } else if (media.mimetype) {
          //                               ext = (media.mimetype.split('/')[1] || '').split('+')[0] || 'bin';
          //                          }

          //                          // const idPartRaw = (msg.id && (msg.id._serialized || msg.id.id)) ? (msg.id._serialized || msg.id.id) : Date.now();
          //                          // const idPart = String(idPartRaw).replace(/[^a-zA-Z0-9-_]/g, '_');
          //                          // const generatedFilename = `${Date.now()}-${idPart}${ext ? '.'+ext : '.bin'}`;

          //                          const idPart = (msg.id && (msg.id._serialized || msg.id.id))
          //                               ? String(msg.id._serialized || msg.id.id).replace(/[^a-zA-Z0-9-_]/g, '_') : Date.now();
          //                          const generatedFilename = `${Date.now()}-${idPart}.${ext || 'bin'}`;
                    
          //                          // Размер файла
          //                          const bytes = Buffer.byteLength(media.data, 'base64');
          //                          const UPLOAD_THRESHOLD = 2 * 1024 * 1024;
          //                          if (bytes > UPLOAD_THRESHOLD) {
          //                               try {
          //                                    const uploaded = await uploadMediaToBackend(userId, generatedFilename, media.data);
          //                                    mediaPayload = {
          //                                         mimetype: media.mimetype,
          //                                         filename: generatedFilename,
          //                                         url: uploaded.url,
          //                                         original_filename: uploaded.name || originalFilename || media.filename || generatedFilename
          //                                    };
          //                               } catch (err) {
          //                                    logger.warn(`[${userId}] uploadMediaToBackend failed`, { error: err.message, mimetype: media.mimetype, bytes });
          //                                    mediaPayload = {
          //                                         mimetype: media.mimetype,
          //                                         filename: generatedFilename,
          //                                         data: media.data,
          //                                         original_filename: originalFilename || media.filename || generatedFilename
          //                                    };
          //                               }
          //                          } else {
          //                               mediaPayload = {
          //                                    mimetype: media.mimetype,
          //                                    filename: generatedFilename,
          //                                    data: media.data,
          //                                    original_filename: originalFilename || media.filename || generatedFilename
          //                               };
          //                          }
          //                     }
          //                } catch (e) {
          //                     logger.warn('media download failed', { error: e.message });
          //                }
          //           }

          //           // компактный безопасный preview raw
          //           let raw_preview = {};
          //           try {
          //                raw_preview = {
          //                     id: msg.id ? (msg.id._serialized || null) : null,
          //                     from: msg.from || null,
          //                     to: msg.to || null,
          //                     author: msg.author || null,
          //                     type: msg.type || null,
          //                     hasMedia: !!msg.hasMedia,
          //                     fromMe: !!msg.fromMe
          //                };
          //           } catch (e) {
          //                raw_preview = { note: 'raw preview failed' };
          //           }

          //           // Исключаем отправку название файла как сообщение
          //           let payloadBody = msg.body || null;
          //           if (msg.hasMedia && payloadBody && typeof payloadBody === 'string') {
          //                const b = payloadBody.trim();
          //                const looksLikeFilename = /\.[a-zA-Z0-9]{1,6}$/.test(b) && b.length < 200;
          //                if (looksLikeFilename) {
          //                     if (looksLikeFilename && originalFilename && (b === originalFilename || b === `"${originalFilename}"` || b === `'${originalFilename}'`)) {
          //                          payloadBody = null;
          //                     }
          //                }
          //           }

          //           // Формируем payload
          //           const payload = {
          //                id: msg.id ? (msg.id._serialized || null) : null,
          //                from: msg.from,
          //                to: msg.to || null, 
          //                phone: contact ? contact.id.user : null,
          //                name: contact ? (contact.pushname || contact.shortName) : null,
          //                author: msg.author || null,
          //                type: msg.type || null,
          //                body: payloadBody,
          //                hasMedia: !!msg.hasMedia,
          //                media: mediaPayload,
          //                timestamp: msg.timestamp,
          //                isGroup: msg.from && String(msg.from).endsWith('@g.us'),
          //                isFromMe: !!msg.fromMe,
          //                raw: raw_preview
          //           };

          //           await tryPostWithRetry(userId, `/wa/message/${userId}`, payload)
          //                .then(() => {
          //                     state._profilePosted = true;
          //                     logger.info(`[${userId}] message -> /wa/message posted`);
          //                }).catch(e => logger.warn(`[${userId}] message -> /wa/message failed: ${e.message}`));
          //      } catch (e) { 
          //           const msgPreview = {
          //                id: msg?.id?._serialized || null,
          //                from: msg?.from || null,
          //                type: msg?.type || null,
          //                hasMedia: !!msg?.hasMedia,
          //                bodySnippet: typeof msg?.body === 'string' ? (msg.body.length > 200 ? msg.body.slice(0,200) + '…' : msg.body) : null
          //           };
          //           logger.error('message handler failed', { error: e && e.message, stack: e && e.stack, msgPreview });
          //      }
          // });

          // // ловим сообщения, созданные (включая собственные исходящие)
          // client.on('message_create', async msg => {
          //      try {
          //      // нас интересуют только сообщения, отправленные самим подключённым аккаунтом
          //      if (!msg.fromMe) return;

          //      logger.info(`[${userId}] Outgoing message created: ${msg.body || '<no body>'}`);

          //      // попробуем получить контакт (может вернуть контакт получателя)
          //      const contact = await msg.getContact().catch(() => null);
          //      const phone = contact ? contact.id?.user : null;

          //      // формируем payload в том же формате, что и для incoming
          //      const payload = {
          //           id: msg.id ? (msg.id._serialized || null) : null,
          //           from: msg.from || null,
          //           to: msg.to || null,
          //           phone: phone,
          //           name: contact ? (contact.pushname || contact.shortName) : null,
          //           author: msg.author || null,
          //           type: msg.type || null,
          //           body: msg.body || null,
          //           hasMedia: !!msg.hasMedia,
          //           media: null,
          //           timestamp: msg.timestamp || Math.floor(Date.now() / 1000),
          //           isGroup: msg.from && String(msg.from).endsWith('@g.us'),
          //           isFromMe: true,
          //           raw: {
          //           fromMe: true
          //           }
          //      };

          //      // Если есть медиа — обработать аналогично вашему message handler (скачать/upload)
          //      if (msg.hasMedia) {
          //           try {
          //           const media = await msg.downloadMedia();
          //           if (media && media.data) {
          //                const generatedFilename = `${Date.now()}-${(msg.id && (msg.id._serialized || msg.id.id)) || 'm'}.bin`;
          //                // для простоты положим base64 в payload — в проде лучше загружать через uploadMediaToBackend
          //                payload.media = {
          //                mimetype: media.mimetype,
          //                data: media.data,
          //                filename: generatedFilename,
          //                original_filename: media.filename || generatedFilename
          //                };
          //           }
          //           } catch (e) {
          //           logger.warn(`[${userId}] failed to download outgoing media`, { error: e && e.message });
          //           }
          //      }

          //      // отправляем на backend (как для входящих)
          //      await tryPostWithRetry(userId, `/wa/message/${userId}`, payload)
          //           .then(() => logger.info(`[${userId}] outgoing -> /wa/message posted`))
          //           .catch(e => logger.warn(`[${userId}] outgoing -> /wa/message failed: ${e.message}`));
          //      } catch (e) {
          //      logger.error('[message_create handler failed]', { error: e && e.stack || e });
          //      }
          // });