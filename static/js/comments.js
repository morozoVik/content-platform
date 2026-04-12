// comments.js - вся логика работы с комментариями

function initComments(postId, csrfToken) {
    // Форма добавления комментария
    const commentForm = document.getElementById('comment-form');
    const commentContent = document.getElementById('comment-content');

    if (commentForm) {
        commentForm.addEventListener('submit', (e) => submitComment(e, postId, csrfToken));
    }

    if (commentContent) {
        commentContent.addEventListener('input', updateCommentCounter);
    }
}

function updateCommentCounter() {
    const counter = document.getElementById('comment-length');
    if (counter) {
        counter.textContent = this.value.length;
    }
}

async function submitComment(e, postId, csrfToken) {
    e.preventDefault();

    const content = document.getElementById('comment-content').value.trim();
    if (!content) {
        alert('Напишите комментарий');
        return;
    }

    const submitBtn = document.getElementById('submit-comment');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Отправка...';

    try {
        const response = await fetch(`/post/${postId}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken,
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify({ content })
        });

        if (response.status === 401) {
            window.location.href = '/auth/login/?next=' + window.location.pathname;
            return;
        }

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'Ошибка при отправке комментария');
        }

        addCommentToDOM(data);
        resetCommentForm();

    } catch (error) {
        alert(error.message || 'Ошибка при отправке комментария');
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<i class="bi bi-send me-2"></i>Отправить';
    }
}

function addCommentToDOM(data) {
    const commentsList = document.getElementById('comments-list');
    const noComments = document.getElementById('no-comments');

    if (noComments) {
        noComments.remove();
    }

    const commentHtml = createCommentHTML(data);
    commentsList.insertAdjacentHTML('afterbegin', commentHtml);

    updateCommentsCount(1);
}

function createCommentHTML(data) {
    return `
        <div class="comment-item d-flex" id="comment-${data.id}">
            <div class="flex-shrink-0">
                <div class="avatar-circle avatar-small">
                    ${escapeHtml(data.initials)}
                </div>
            </div>
            <div class="flex-grow-1 ms-3">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <span class="comment-author">${escapeHtml(data.author)}</span>
                        ${data.is_author ? '<span class="badge bg-primary comment-badge">Автор</span>' : ''}
                        ${data.is_premium ? '<span class="badge bg-gradient-premium comment-badge">Premium</span>' : ''}
                    </div>
                    <div class="d-flex align-items-center">
                        <small class="comment-meta me-3">
                            <i class="bi bi-clock me-1"></i>${data.created_at}
                        </small>
                    </div>
                </div>
                <p class="comment-content mt-2">${escapeHtml(data.content)}</p>
            </div>
        </div>
    `;
}

function escapeHtml(unsafe) {
    if (!unsafe) return '';
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function resetCommentForm() {
    document.getElementById('comment-content').value = '';
    document.getElementById('comment-length').textContent = '0';
}

function updateCommentsCount(increment) {
    const countElement = document.getElementById('comments-count');
    if (countElement) {
        const current = parseInt(countElement.textContent) || 0;
        countElement.textContent = current + increment;
    }
}