function togglePasswordVisibility(fieldId, iconId) {
    const passwordInput = document.getElementById(fieldId);
    const passwordIcon = document.getElementById(iconId);

    if (passwordInput.type === 'password') {
        passwordInput.type = 'text';
        passwordIcon.src = '/public/images/off.ico';
    } else {
        passwordInput.type = 'password';
        passwordIcon.src = '/public/images/on.ico';
    }
}
