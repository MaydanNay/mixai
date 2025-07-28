// index.js
const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');

// 1) Создаём клиента. 
// LocalAuth: автоматически хранит и грузит сессию в папке .wwebjs_auth
const client = new Client({
    authStrategy: new LocalAuth(), 
    puppeteer: {
        headless: true,
        args: [
          '--no-sandbox',
          '--disable-setuid-sandbox',
        ]
    }
});

// 2) Отрисовка QR-кода в консоли
client.on('qr', qr => {
    console.log('QR-код получен, отсканируйте в WhatsApp:');
    qrcode.generate(qr, { small: true });
});

// 3) Когда клиент готов (сессия восстановлена)
client.on('ready', () => {
    console.log('✅ WhatsApp клиент готов!');
});

// 4) Обработка входящих сообщений
client.on('message', msg => {
    console.log(`Получено сообщение от ${msg.from}: ${msg.body}`);

    // пример: авто-ответ «Привет!» если написали «hi»
    if (msg.body.toLowerCase() === 'hi') {
        msg.reply('Привет! Как дела?');
    }
});

// 5) Пример функции для отправки сообщения вручную
async function sendMessage(toNumber, text) {
    // toNumber в формате '71234567890@c.us'
    const chatId = `${toNumber}@c.us`;
    await client.sendMessage(chatId, text);
    console.log(`Сообщение "${text}" отправлено на ${toNumber}`);
}

// 6) Инициализируем
client.initialize();

// Экспортируем sendMessage, если хотите вызывать из других модулей
module.exports = { sendMessage };
