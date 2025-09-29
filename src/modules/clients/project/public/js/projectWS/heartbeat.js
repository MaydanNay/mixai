// src/modules/clients/project/public/js/projectWS/heartbeat.js

import { PING_INTERVAL_MS, PONG_WAIT_MS, MAX_MISSED_PONGS } from './constants.js';

/**
 * startSocketHeartbeat(socket)
 * clearSocketHeartbeat(socket)

 * Добавляет интервал отправки ping и таймаут для ожидания pong.
 * Socket объект получает поля: __hbInterval, __hbTimeout, __missedPongs
*/

export function clearSocketHeartbeat(s) {
    try {
        if (!s) return;
        if (s.__hbInterval) { clearInterval(s.__hbInterval); s.__hbInterval = null; }
        if (s.__hbTimeout)  { clearTimeout(s.__hbTimeout);  s.__hbTimeout  = null; }
        s.__missedPongs = 0;
    } catch (e) {
        console.warn('clearSocketHeartbeat failed', e);
    }
}

export function startSocketHeartbeat(s) {
    try {
        if (!s) return;
        clearSocketHeartbeat(s);
        s.__missedPongs = 0;
        s.__hbInterval = setInterval(() => {
            try {
                if (!s || s.readyState !== WebSocket.OPEN) return;
                try { 
                    s.send(JSON.stringify({ type: 'ping' })); 
                } catch(e) { 
                    console.warn('send ping failed', e); 
                }

                if (s.__hbTimeout) { clearTimeout(s.__hbTimeout); s.__hbTimeout = null; }
                s.__hbTimeout = setTimeout(() => {
                    try {
                        s.__missedPongs = (s.__missedPongs || 0) + 1;
                        if (s.__missedPongs >= MAX_MISSED_PONGS) {
                            try { if (s && (s.readyState === WebSocket.OPEN || s.readyState === WebSocket.CONNECTING)) s.close(4000, 'missed_pongs'); } catch(e){}
                        }
                    } catch (e) { 
                        console.warn('heartbeat timeout handler failed', e); 
                    }
                }, PONG_WAIT_MS);
            } catch (e) { 
                console.warn('heartbeat interval error', e); 
            }
        }, PING_INTERVAL_MS);
    } catch(e) { 
        console.warn('startSocketHeartbeat failed', e); 
    }
}
