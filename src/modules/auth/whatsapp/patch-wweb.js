// src/modules/auth/whatsapp/scripts/patch-wweb.js
const fs = require('fs');
const p = 'node_modules/whatsapp-web.js/src/Client.js';
try {
  if (fs.existsSync(p)) {
    let s = fs.readFileSync(p, 'utf8');
    const re = /window\.Store\.User\.getMaybeMeUser\(\)/g;
    const repl = '((window.Store && window.Store.User && typeof window.Store.User.getMaybeMeUser===\"function\") ? window.Store.User.getMaybeMeUser() : (window.Store && window.Store.User && typeof window.Store.User.getMeUser===\"function\") ? window.Store.User.getMeUser() : null)';
    if (re.test(s)) {
      s = s.replace(re, repl);
      fs.writeFileSync(p, s, 'utf8');
      console.log('[patch-wweb] patched', p);
    } else {
      console.log('[patch-wweb] pattern not found, nothing to patch');
    }
  } else {
    console.log('[patch-wweb] file not found:', p);
  }
} catch (e) {
  console.error('[patch-wweb] error', e && e.stack || e);
  process.exit(0); // do not fail install
}
