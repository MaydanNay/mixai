// cartStore.js
(function(){
    const KEY = 'cart';
    function safeParse(v){ try { return JSON.parse(v||'[]'); } catch(e){ return []; } }
    function load(){ return safeParse(localStorage.getItem(KEY)); }
    function save(cart){ localStorage.setItem(KEY, JSON.stringify(cart || [])); }

    function normalizeItem(item){
        return {
            name: String(item.name || '').trim(),
            image: item.image || '',
            price: Number(item.price || item.unitPrice || 0) || 0,
            quantity: Math.max(1, parseInt(item.quantity || 1, 10) || 1)
        };
    }

    function add(item){
        const it = normalizeItem(item);
        const cart = load();
        const ex = cart.find(i => i.name === it.name && i.price === it.price);
        if (ex) ex.quantity = (ex.quantity || 0) + it.quantity; else cart.push(it);
        save(cart);
        return cart;
    }

    function remove(index){
        const cart = load();
        if (index >=0 && index < cart.length) cart.splice(index,1);
        save(cart); return cart;
    }

    function updateQuantity(index, qty){
        const cart = load();
        if (index >=0 && index < cart.length) cart[index].quantity = Math.max(1, parseInt(qty||1,10)||1);
        save(cart); return cart;
    }

    function clear(){ localStorage.removeItem(KEY); return []; }

    function totalItems(){
        return load().reduce((s,i)=> s + (Number(i.quantity)||0), 0);
    }

    function totalPrice(){
        return load().reduce((s,i)=> s + (Number(i.price)||0) * (Number(i.quantity)||0), 0);
    }

    function getSanitizedForBackend(){
        return load().map(i => ({
            name: i.name,
            price: Number(i.price) || 0,
            image: i.image || '',
            quantity: Number(i.quantity) || 1
        }));
    }

    window.CartStore = { load, save, add, remove, updateQuantity, clear, totalItems, totalPrice, getSanitizedForBackend };
})();
