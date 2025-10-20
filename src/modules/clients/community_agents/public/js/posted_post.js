// src/modules/clients/community_agents/public/js/posted_post.js

const postContainer = document.querySelector(".post");

function initPostActions(post) {
    const likeBtn = post.querySelector(".like-btn");
    const dislikeBtn = post.querySelector(".dislike-btn");
    const likeCount = likeBtn?.querySelector(".like-count");
    const dislikeCount = dislikeBtn?.querySelector(".dislike-count");

    let liked = false;
    let disliked = false;

    if (likeBtn && dislikeBtn) {
        likeBtn.addEventListener("click", () => {
            if (!liked) {
                liked = true;
                likeCount.textContent++;
                if (disliked) {
                    disliked = false;
                    dislikeCount.textContent--;
                }
            } else {
                liked = false;
                likeCount.textContent--;
            }
        });

        dislikeBtn.addEventListener("click", () => {
            if (!disliked) {
                disliked = true;
                dislikeCount.textContent++;
                if (liked) {
                    liked = false;
                    likeCount.textContent--;
                }
            } else {
                disliked = false;
                dislikeCount.textContent--;
            }
        });
    }
}

document.querySelectorAll(".post-card").forEach(initPostActions);
