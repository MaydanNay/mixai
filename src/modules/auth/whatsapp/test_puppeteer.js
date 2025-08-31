// test_puppeteer.js
const puppeteer = require('puppeteer-core');

(async () => {
  try {
    const browser = await puppeteer.launch({
      executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/usr/bin/chromium-browser',
      args: ['--no-sandbox', '--disable-setuid-sandbox']
    });
    const v = await browser.version();
    console.log('Launched browser:', v);
    const page = await browser.newPage();
    await page.goto('about:blank');
    console.log('Page created, userAgent:', await page.evaluate(() => navigator.userAgent));
    await browser.close();
    process.exit(0);
  } catch (e) {
    console.error('Puppeteer test failed:', e && (e.stack || e));
    process.exit(2);
  }
})();
