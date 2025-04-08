// Обновление access-токена
setInterval(() => {
    fetch('/refresh', { method: 'POST', credentials: 'include' })
      .then(response => response.json())
      .then(data => {
          console.log('Tokens refreshed', data);
      })
      .catch(error => console.error('Error refreshing tokens:', error));
}, 55 * 60 * 1000);
