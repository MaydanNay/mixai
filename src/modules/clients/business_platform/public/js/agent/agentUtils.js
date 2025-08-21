(function(window){
    'use strict';
    const ns = {};

    ns.q = function(id){ return document.getElementById(id); };
    ns.safeAddListener = function(id, evt, fn){
        const el = ns.q(id);
        if (el) el.addEventListener(evt, fn);
    };

    ns.timeAgoISO = function(iso){
        if(!iso) return 'только что';
        const t = new Date(iso).getTime();
        const d = Date.now() - t;
        const m = Math.round(d/60000);
        if (m < 1) return 'только что';
        if (m < 60) return m + ' мин назад';
        const h = Math.round(m/60);
        if (h < 24) return h + ' ч назад';
        const day = Math.round(h/24);
        return day + ' дн назад';
    };

    // expose
    window.AgentUtils = ns;
})(window);
