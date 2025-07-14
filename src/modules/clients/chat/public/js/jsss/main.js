// import { sendMessage, addAttachedFile, getAttachedFiles, clearAttachedFiles, resizeInput } from '/chat/js/chat.js';
// import { openMediaModal } from '/chat/js/media.js';
// import { openImageGallery } from '/chat/js/gallery.js';

// document.addEventListener("DOMContentLoaded", function () {
//     const attachButton = document.querySelector(".attach-button");
//     const attachedMediaContainer = document.getElementById("attached-media-container");
//     const messageInput = document.getElementById("message-input");
//     const sendBtn = document.querySelector(".send-button");

//     if (!attachButton) {
//         console.error("Attach button not found!");
//         return;
//     }

//     attachButton.addEventListener("click", function () {
//         console.log("Attach button clicked");
//         const input = document.createElement("input");
//         input.type = "file";
//         input.accept = "image/*,video/*,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document";
//         input.multiple = false;

//         input.addEventListener("change", function (event) {
//             console.log("File selected:", event.target.files[0]);
//             const file = event.target.files[0];
//             if (!file) return;

//             if (attachedMediaContainer.children.length >= 10) {
//                 showNotification("Нельзя прикрепить больше 10 файлов!");
//                 return;
//             }

//             const reader = new FileReader();
//             reader.onload = function (e) {
//                 const fileData = {
//                     type: file.type,
//                     url: e.target.result
//                 };

//                 addAttachedFile(fileData);
//                 const index = getAttachedFiles().length - 1;

//                 const wrapper = document.createElement("div");
//                 wrapper.style.position = "relative";
//                 wrapper.dataset.index = index;

//                 const isImage = file.type.startsWith("image");
//                 const isVideo = file.type.startsWith("video");
//                 let mediaElement;
//                 if (isImage) {
//                     mediaElement = document.createElement("img");
//                     mediaElement.classList.add("message-image");
//                 } else if (isVideo) {
//                     mediaElement = document.createElement("video");
//                     mediaElement.controls = true;
//                 } else {
//                     mediaElement = document.createElement("div");
//                     mediaElement.textContent = "📄";
//                     mediaElement.style.width = "60px";
//                     mediaElement.style.height = "60px";
//                     mediaElement.style.display = "flex";
//                     mediaElement.style.alignItems = "center";
//                     mediaElement.style.justifyContent = "center";
//                     mediaElement.style.background = "#f0f0f0";
//                     mediaElement.style.borderRadius = "5px";
//                 }
//                 if (isImage || isVideo) {
//                     mediaElement.src = fileData.url;
//                 }
//                 mediaElement.style.width = "60px";
//                 mediaElement.style.height = "60px";
//                 mediaElement.style.borderRadius = "5px";
//                 mediaElement.style.cursor = "pointer";
//                 mediaElement.addEventListener("click", function () {
//                     const currentIndex = parseInt(wrapper.dataset.index, 10);
//                     if (isImage) {
//                         openImageGallery(fileData.url);
//                     } else {
//                         openMediaModal(getAttachedFiles(), currentIndex);
//                     }
//                 });

//                 const removeBtn = document.createElement("button");
//                 removeBtn.textContent = "×";
//                 removeBtn.classList.add("close-btn");
//                 removeBtn.style.position = "absolute";
//                 removeBtn.style.top = "-5px";
//                 removeBtn.style.right = "-5px";
//                 removeBtn.style.background = "#cfcfcfe2";
//                 removeBtn.style.color = "#000000";
//                 removeBtn.style.border = "none";
//                 removeBtn.style.cursor = "pointer";
//                 removeBtn.style.borderRadius = "50%";
//                 removeBtn.style.width = "15px";
//                 removeBtn.style.height = "15px";
//                 removeBtn.style.fontSize = "15px";
//                 removeBtn.style.lineHeight = "10px";
//                 removeBtn.style.textAlign = "center";
//                 removeBtn.addEventListener("click", function () {
//                     const indexToRemove = parseInt(wrapper.dataset.index, 10);
//                     const files = getAttachedFiles();
//                     files.splice(indexToRemove, 1);
//                     wrapper.remove();
//                 });

//                 wrapper.appendChild(mediaElement);
//                 wrapper.appendChild(removeBtn);
//                 attachedMediaContainer.appendChild(wrapper);
//             };

//             reader.readAsDataURL(file);
//         });

//         console.log("Opening file input");
//         input.click();
//     });

//     if (sendBtn) {
//         sendBtn.addEventListener("click", sendMessage);
//     } else {
//         console.error("Send button not found!");
//     }
// });





// // import { sendMessage, addAttachedFile, getAttachedFiles, clearAttachedFiles, resizeInput } from '/chat/js/chat.js';
// // import { openMediaModal } from '/chat/js/media.js';
// // import { openImageGallery } from '/chat/js/gallery.js';

// // document.addEventListener("DOMContentLoaded", function () {
// //     const attachButton = document.querySelector(".attach-button");
// //     const attachedMediaContainer = document.getElementById("attached-media-container");
// //     const messageInput = document.getElementById("message-input");
// //     const sendBtn = document.querySelector(".send-button");

// //     if (!attachButton) {
// //         console.error("Attach button not found!");
// //         return;
// //     }

// //     attachButton.addEventListener("click", function () {
// //         console.log("Attach button clicked");
// //         const input = document.createElement("input");
// //         input.type = "file";
// //         input.accept = "image/*,video/*,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document";
// //         input.multiple = false;

// //         input.addEventListener("change", function (event) {
// //             console.log("File selected:", event.target.files[0]);
// //             const file = event.target.files[0];
// //             if (!file) return;

// //             if (attachedMediaContainer.children.length >= 10) {
// //                 showNotification("Нельзя прикрепить больше 10 файлов!");
// //                 return;
// //             }

// //             const reader = new FileReader();
// //             reader.onload = function (e) {
// //                 const fileData = {
// //                     type: file.type,
// //                     url: e.target.result
// //                 };

// //                 addAttachedFile(fileData);
// //                 const index = getAttachedFiles().length - 1;

// //                 const wrapper = document.createElement("div");
// //                 wrapper.style.position = "relative";
// //                 wrapper.dataset.index = index;

// //                 const isImage = file.type.startsWith("image");
// //                 const isVideo = file.type.startsWith("video");
// //                 let mediaElement;
// //                 if (isImage) {
// //                     mediaElement = document.createElement("img");
// //                     mediaElement.classList.add("message-image");
// //                 } else if (isVideo) {
// //                     mediaElement = document.createElement("video");
// //                     mediaElement.controls = true;
// //                 } else {
// //                     mediaElement = document.createElement("div");
// //                     mediaElement.textContent = "📄";
// //                     mediaElement.style.width = "60px";
// //                     mediaElement.style.height = "60px";
// //                     mediaElement.style.display = "flex";
// //                     mediaElement.style.alignItems = "center";
// //                     mediaElement.style.justifyContent = "center";
// //                     mediaElement.style.background = "#f0f0f0";
// //                     mediaElement.style.borderRadius = "5px";
// //                 }
// //                 if (isImage || isVideo) {
// //                     mediaElement.src = fileData.url;
// //                 }
// //                 mediaElement.style.width = "60px";
// //                 mediaElement.style.height = "60px";
// //                 mediaElement.style.borderRadius = "5px";
// //                 mediaElement.style.cursor = "pointer";
// //                 mediaElement.addEventListener("click", function () {
// //                     const currentIndex = parseInt(wrapper.dataset.index, 10);
// //                     if (isImage) {
// //                         openImageGallery(fileData.url);
// //                     } else {
// //                         openMediaModal(getAttachedFiles(), currentIndex);
// //                     }
// //                 });

// //                 const removeBtn = document.createElement("button");
// //                 removeBtn.textContent = "×";
// //                 removeBtn.classList.add("close-btn");
// //                 removeBtn.style.position = "absolute";
// //                 removeBtn.style.top = "-5px";
// //                 removeBtn.style.right = "-5px";
// //                 removeBtn.style.background = "#cfcfcfe2";
// //                 removeBtn.style.color = "#000000";
// //                 removeBtn.style.border = "none";
// //                 removeBtn.style.cursor = "pointer";
// //                 removeBtn.style.borderRadius = "50%";
// //                 removeBtn.style.width = "15px";
// //                 removeBtn.style.height = "15px";
// //                 removeBtn.style.fontSize = "15px";
// //                 removeBtn.style.lineHeight = "10px";
// //                 removeBtn.style.textAlign = "center";
// //                 removeBtn.addEventListener("click", function () {
// //                     const indexToRemove = parseInt(wrapper.dataset.index, 10);
// //                     const files = getAttachedFiles();
// //                     files.splice(indexToRemove, 1);
// //                     wrapper.remove();
// //                 });

// //                 wrapper.appendChild(mediaElement);
// //                 wrapper.appendChild(removeBtn);
// //                 attachedMediaContainer.appendChild(wrapper);
// //             };

// //             reader.readAsDataURL(file);
// //         });

// //         console.log("Opening file input");
// //         input.click();
// //     });

// //     sendBtn.addEventListener("click", sendMessage);
// // });

