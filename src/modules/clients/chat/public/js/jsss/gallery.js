// export function openImageGallery(startSrc) {
//     let images = Array.from(document.querySelectorAll('.message-image')).map(img => img.src);
//     let currentIndex = images.indexOf(startSrc);
//     if (currentIndex < 0) currentIndex = 0;

//     const overlay = document.createElement('div');
//     overlay.className = 'image-viewer-overlay';
//     overlay.innerHTML = `
//         <div class="image-viewer-content">
//             <button class="image-viewer-close">×</button>
//             <button class="image-viewer-prev">❮</button>
//             <img src="${images[currentIndex]}" alt="Preview" class="image-viewer-img"/>
//             <button class="image-viewer-next">❯</button>
//         </div>
//     `;
//     document.body.appendChild(overlay);

//     const imgEl = overlay.querySelector('.image-viewer-img');
//     const closeBtn = overlay.querySelector('.image-viewer-close');
//     const prevBtn = overlay.querySelector('.image-viewer-prev');
//     const nextBtn = overlay.querySelector('.image-viewer-next');

//     function updateImage() {
//         imgEl.src = images[currentIndex];
//         imgEl.classList.remove('zoomed');
//     }

//     prevBtn.onclick = (e) => {
//         e.stopPropagation();
//         currentIndex = (currentIndex - 1 + images.length) % images.length;
//         updateImage();
//     };
//     nextBtn.onclick = (e) => {
//         e.stopPropagation();
//         currentIndex = (currentIndex + 1) % images.length;
//         updateImage();
//     };

//     imgEl.onclick = (e) => {
//         e.stopPropagation();
//         imgEl.classList.toggle('zoomed');
//     };

//     overlay.onclick = (e) => {
//         if (e.target === overlay || e.target === closeBtn) {
//             document.body.removeChild(overlay);
//         }
//     };
// }

// document.getElementById('chat-messages').addEventListener('click', e => {
//     if (e.target.classList.contains('message-image')) {
//         openImageGallery(e.target.src);
//     }
// });








// // export function openImageGallery(startSrc) {
// //     let images = Array.from(document.querySelectorAll('.message-image')).map(img => img.src);
// //     let currentIndex = images.indexOf(startSrc);
// //     if (currentIndex < 0) currentIndex = 0;

// //     const overlay = document.createElement('div');
// //     overlay.className = 'image-viewer-overlay';
// //     overlay.innerHTML = `
// //         <div class="image-viewer-content">
// //             <button class="image-viewer-close">×</button>
// //             <button class="image-viewer-prev">❮</button>
// //             <img src="${images[currentIndex]}" alt="Preview" 
// //             class="image-viewer-img"/>
// //             <button class="image-viewer-next">❯</button>
// //         </div>
// //     `;
// //     document.body.appendChild(overlay);

// //     const imgEl = overlay.querySelector('.image-viewer-img');
// //     const closeBtn = overlay.querySelector('.image-viewer-close');
// //     const prevBtn = overlay.querySelector('.image-viewer-prev');
// //     const nextBtn = overlay.querySelector('.image-viewer-next');

// //     function updateImage() {
// //         imgEl.src = images[currentIndex];
// //         imgEl.classList.remove('zoomed');
// //     }

// //     prevBtn.onclick = (e) => {
// //         e.stopPropagation();
// //         currentIndex = (currentIndex - 1 + images.length) % images.length;
// //         updateImage();
// //     };
// //     nextBtn.onclick = (e) => {
// //         e.stopPropagation();
// //         currentIndex = (currentIndex + 1) % images.length;
// //         updateImage();
// //     };

// //     imgEl.onclick = (e) => {
// //         e.stopPropagation();
// //         imgEl.classList.toggle('zoomed');
// //     };

// //     overlay.onclick = (e) => {
// //         if (e.target === overlay || e.target === closeBtn) {
// //             document.body.removeChild(overlay);
// //         }
// //     };
// // }

// // document.getElementById('chat-messages').addEventListener('click', e => {
// //     if (e.target.classList.contains('message-image')) {
// //         openImageGallery(e.target.src);
// //     }
// // });
