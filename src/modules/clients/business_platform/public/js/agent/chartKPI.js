(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;

    function drawMainChart(){
        const c = U.q('main-chart');
        if (!c) return;
        const raw = (function(){ try { return JSON.parse(c.dataset.metrics || 'null'); } catch(e){ return null;} })();
        const a = (Array.isArray(raw) && raw.length>0) ? raw : (new Array(24).fill(0).map((_,i)=> Math.round(Math.random()*20 + (i%5)*5)));
        const ctx = c.getContext('2d');
        const ratio = window.devicePixelRatio || 1;
        const w = Math.floor(c.clientWidth * ratio);
        const h = Math.floor(160 * ratio);
        c.width = w; c.height = h; c.style.height = '160px';
        ctx.clearRect(0,0,w,h);

        const max = Math.max(...a) || 1;
        const grad = ctx.createLinearGradient(0,0,0,h);
        grad.addColorStop(0, 'rgba(127,232,244,0.18)');
        grad.addColorStop(1, 'rgba(59,130,246,0.02)');

        const lineGrad = ctx.createLinearGradient(0,0,w,0);
        lineGrad.addColorStop(0, '#7fe8f4');
        lineGrad.addColorStop(1, '#3b82f6');

        ctx.beginPath();
        a.forEach((v,i) => {
            const x = (i/(a.length-1)) * (w-12) + 6;
            const y = h - (v/max) * (h-20) - 10;
            if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
        });
        ctx.lineTo(w-6, h-10); ctx.lineTo(6, h-10); ctx.closePath();
        ctx.fillStyle = grad; ctx.fill();

        ctx.beginPath();
        a.forEach((v,i) => {
            const x = (i/(a.length-1)) * (w-12) + 6;
            const y = h - (v/max) * (h-20) - 10;
            if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
        });
        ctx.lineWidth = 2.5 * ratio; ctx.strokeStyle = lineGrad; ctx.stroke();

        ctx.fillStyle = '#ffffff';
        a.forEach((v,i) => {
            const x = (i/(a.length-1)) * (w-12) + 6;
            const y = h - (v/max) * (h-20) - 10;
            ctx.beginPath(); ctx.arc(x, y, 2 * ratio, 0, Math.PI*2); ctx.fill();
        });
    }

    function computeAndRenderKPI(){
        const c = U.q('main-chart');
        const metricsRaw = (function(){
            try { return JSON.parse(c && c.dataset.metrics || 'null'); } catch(e) { return null; }
        })();
        const series24 = Array.isArray(metricsRaw) && metricsRaw.length === 24 ? metricsRaw : (new Array(24).fill(0).map((_,i)=> Math.round(Math.random()*20 + (i%5)*5)));
        const requestsToday = series24.reduce((s,v)=>s+v, 0);
        const avgLatency = (typeof AGENT_AVG_LATENCY !== 'undefined') ? AGENT_AVG_LATENCY : Math.round(200 + Math.random()*300);
        const convRate = (typeof AGENT_CONV_RATE !== 'undefined') ? AGENT_CONV_RATE : +(Math.random()*5 + 1).toFixed(1);
        const csat = (typeof AGENT_CSAT !== 'undefined') ? AGENT_CSAT : +(Math.random()*20 + 80).toFixed(1);
        const series7 = new Array(7).fill(0).map(()=> Math.round(Math.random()*200 + 20));
        const series30 = new Array(30).fill(0).map(()=> Math.round(Math.random()*200 + 20));
        const sum7 = series7.reduce((s,v)=>s+v,0);
        const sum30 = series30.reduce((s,v)=>s+v,0);

        const el = U.q('kpi-requests'); if (el) el.textContent = requestsToday;
        const elLat = U.q('kpi-latency'); if (elLat) elLat.textContent = avgLatency + ' ms';
        const elConv = U.q('kpi-conv'); if (elConv) elConv.textContent = convRate + '%';
        const elCsat = U.q('kpi-csat'); if (elCsat) elCsat.textContent = csat + '%';
        const lastActivityText = (typeof AGENT_LAST_ACTIVITY !== 'undefined') ? AGENT_LAST_ACTIVITY : '';
        const lastText = lastActivityText ? U.timeAgoISO(lastActivityText) : U.timeAgoISO(new Date(Date.now() - (12*60*1000)).toISOString());
        if (U.q('last-activity-text')) U.q('last-activity-text').textContent = lastText;
        if (U.q('requests-today-inline')) U.q('requests-today-inline').textContent = requestsToday;
        if (U.q('conv-inline')) U.q('conv-inline').textContent = convRate;

        function setTrend(id, value, ref){
            const el = U.q(id);
            if (!el) return;
            const up = value >= ref;
            el.className = 'kpi-trend ' + (up ? 'up' : 'down');
            el.textContent = (up ? '↑' : '↓') + ' ' + Math.abs(Math.round(((value - ref) / (ref || 1)) * 100)) + '%';
        }
        setTrend('kpi-requests-trend', requestsToday, Math.round(sum7/7));
        setTrend('kpi-latency-trend', avgLatency, Math.round( (series7.reduce((s,v)=>s+v,0) / 7) || 200 ));
        setTrend('kpi-conv-trend', convRate, +(Math.random()*3 + 1).toFixed(1));
        setTrend('kpi-csat-trend', csat, +(80).toFixed(1));

        // tooltip handlers
        const tooltip = U.q('kpi-tooltip');
        document.querySelectorAll('.kpi-card').forEach(card=>{
            card.addEventListener('mouseenter', (e)=>{
                const k = card.dataset.kpi;
                let html = '<div style="font-weight:800;margin-bottom:6px;">Данные за период</div>';
                if (k === 'requests'){
                    html += `<div>Сегодня: <strong>${requestsToday}</strong></div>`;
                    html += `<div>За 7 дней: <strong>${sum7}</strong></div>`;
                    html += `<div>За 30 дней: <strong>${sum30}</strong></div>`;
                } else if (k === 'latency'){
                    html += `<div>Средняя сейчас: <strong>${avgLatency} ms</strong></div>`;
                    html += `<div>7d (mock): <strong>${Math.round(Math.random()*200 + 150)} ms</strong></div>`;
                    html += `<div>30d (mock): <strong>${Math.round(Math.random()*250 + 150)} ms</strong></div>`;
                } else if (k === 'conv'){
                    html += `<div>Сегодня: <strong>${convRate}%</strong></div>`;
                    html += `<div>7d avg: <strong>${(Math.random()*3 + 1).toFixed(1)}%</strong></div>`;
                    html += `<div>30d avg: <strong>${(Math.random()*3 + 1).toFixed(1)}%</strong></div>`;
                } else if (k === 'csat'){
                    html += `<div>Сегодня: <strong>${csat}%</strong></div>`;
                    html += `<div>7d avg: <strong>${(Math.random()*4 + 80).toFixed(1)}%</strong></div>`;
                    html += `<div>30d avg: <strong>${(Math.random()*4 + 80).toFixed(1)}%</strong></div>`;
                }
                if (tooltip) {
                    tooltip.innerHTML = html;
                    tooltip.style.display = 'block';
                    const rect = card.getBoundingClientRect();
                    tooltip.style.left = (rect.left + window.scrollX + rect.width/2 - tooltip.offsetWidth/2) + 'px';
                    tooltip.style.top = (rect.top + window.scrollY - tooltip.offsetHeight - 10) + 'px';
                }
            });
            card.addEventListener('mouseleave', ()=> { if (U.q('kpi-tooltip')) U.q('kpi-tooltip').style.display = 'none'; });
        });
    }

    function init(){
        drawMainChart();
        computeAndRenderKPI();
        let resizeTimer;
        window.addEventListener('resize', ()=> {
            clearTimeout(resizeTimer);
            resizeTimer = setTimeout(()=> { try { drawMainChart(); } catch(e) {} }, 120);
        });
    }

    document.addEventListener('DOMContentLoaded', init);
})();
