(function(){
  const btn = document.getElementById('notification-button');
  if (!btn) return;

  btn.addEventListener('click', () => {
    // сохранение в sessionStorage как страховка (работает при редиректах)
    try { sessionStorage.setItem('notifications_return_to', location.pathname + location.search); } catch(e) {}

    // защита от двойного клика
    btn.disabled = true;

    const ret = location.pathname + location.search;
    const target = '/notifications?return_to=' + encodeURIComponent(ret);
    window.location.href = target;
  }, { once: true }); // once:true — автоматически один раз
})();
