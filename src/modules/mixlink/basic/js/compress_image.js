// function compressImage(file, callback) {
//     const reader = new FileReader();
//     reader.readAsDataURL(file);
    
//     reader.onload = function (event) {
//         const img = new Image();
//         img.src = event.target.result;

//         img.onload = function () {
//             const canvas = document.createElement("canvas");
//             const ctx = canvas.getContext("2d");

//             // Уменьшаем размер (например, если картинка больше 800px по ширине)
//             const MAX_WIDTH = 800;
//             const scaleSize = MAX_WIDTH / img.width;
//             canvas.width = MAX_WIDTH;
//             canvas.height = img.height * scaleSize;

//             ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

//             // Конвертируем в WebP (с качеством 80%)
//             canvas.toBlob(
//                 (blob) => {
//                     callback(blob);
//                 },
//                 "image/webp",
//                 0.8
//             );
//         };
//     };
// }

