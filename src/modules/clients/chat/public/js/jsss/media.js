// export function openMediaModal(gallery, currentIndex) {
//     let modal = document.getElementById("media-modal");
//     if (!modal) {
//         modal = document.createElement("div");
//         modal.id = "media-modal";
//         modal.style.position = "fixed";
//         modal.style.top = "0";
//         modal.style.left = "0";
//         modal.style.width = "100%";
//         modal.style.height = "100%";
//         modal.style.backgroundColor = "rgba(0,0,0,0.8)";
//         modal.style.display = "flex";
//         modal.style.alignItems = "center";
//         modal.style.justifyContent = "center";
//         modal.style.zIndex = "10000";
//         document.body.appendChild(modal);
//         modal.addEventListener("click", function () {
//             modal.style.display = "none";
//         });
//     } else {
//         modal.innerHTML = "";
//         modal.style.display = "flex";
//     }

//     const mediaContainer = document.createElement("div");
//     mediaContainer.style.position = "relative";

//     const fileData = gallery[currentIndex];
//     let media;
//     if (fileData.type.startsWith("image")) {
//         media = document.createElement("img");
//         media.src = fileData.url;
//         media.style.maxWidth = "80%";
//         media.style.maxHeight = "80%";
//     } else {
//         media = document.createElement("video");
//         media.src = fileData.url;
//         media.controls = true;
//         media.style.maxWidth = "90%";
//         media.style.maxHeight = "90%";
//     }
//     mediaContainer.appendChild(media);
//     modal.appendChild(mediaContainer);

//     // Если в галерее больше одного файла, добавляем кнопки для навигации
//     if (gallery.length > 1) {
//         const leftArrow = document.createElement("button");
//         leftArrow.textContent = "<";
//         leftArrow.style.position = "absolute";
//         leftArrow.style.left = "10px";
//         leftArrow.style.top = "50%";
//         leftArrow.style.transform = "translateY(-50%)";
//         leftArrow.style.fontSize = "2em";
//         leftArrow.style.background = "none";
//         leftArrow.style.border = "none";
//         leftArrow.style.color = "#fff";
//         leftArrow.style.cursor = "pointer";
//         leftArrow.addEventListener("click", function (e) {
//             e.stopPropagation();
//             let newIndex = currentIndex - 1;
//             if (newIndex < 0) newIndex = gallery.length - 1;
//             openMediaModal(gallery, newIndex);
//         });
//         modal.appendChild(leftArrow);

//         const rightArrow = document.createElement("button");
//         rightArrow.textContent = ">";
//         rightArrow.style.position = "absolute";
//         rightArrow.style.right = "10px";
//         rightArrow.style.top = "50%";
//         rightArrow.style.transform = "translateY(-50%)";
//         rightArrow.style.fontSize = "2em";
//         rightArrow.style.background = "none";
//         rightArrow.style.border = "none";
//         rightArrow.style.color = "#fff";
//         rightArrow.style.cursor = "pointer";
//         rightArrow.addEventListener("click", function (e) {
//             e.stopPropagation();
//             let newIndex = currentIndex + 1;
//             if (newIndex >= gallery.length) newIndex = 0;
//             openMediaModal(gallery, newIndex);
//         });
//         modal.appendChild(rightArrow);
//     }

//     // Предотвращаем закрытие модального окна при клике по контейнеру с медиа
//     mediaContainer.addEventListener("click", function (e) {
//         e.stopPropagation();
//     });
// }