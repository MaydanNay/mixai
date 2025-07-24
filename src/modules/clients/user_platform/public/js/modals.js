document.addEventListener('DOMContentLoaded', () => {
    const btn   = document.getElementById('business_niche_btn');
    const list  = document.getElementById('business_niche_list');
    const input = document.getElementById('business_niche');
  
    // Показать/скрыть список
    btn.addEventListener('click', e => {
      e.stopPropagation();
      list.style.display = list.style.display === 'block' ? 'none' : 'block';
    });
  
    // Выбор опции
    list.querySelectorAll('li').forEach(li => {
      li.addEventListener('click', e => {
        const val = li.getAttribute('data-value');
        btn.querySelector('.btn-text').textContent = val;
        input.value = val;
        list.style.display = 'none';
      });
    });
  
    // Закрыть, если кликнули вне
    document.addEventListener('click', () => {
      list.style.display = 'none';
    });
  });
  