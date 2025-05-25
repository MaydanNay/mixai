document.addEventListener('DOMContentLoaded', () => {
    const dropdowns = document.querySelectorAll('.input-dropdown');

    dropdowns.forEach(dropdown => {
        const button = dropdown.querySelector('.dropdown-btn');
        const list = dropdown.querySelector('.dropdown-list');
        const hiddenInput = dropdown.querySelector('input[type="hidden"]');
        const buttonText = button.querySelector('.btn-text');

        // Toggle dropdown on button click
        button.addEventListener('click', (e) => {
            e.preventDefault(); // Prevent form submission if button is inside a form
            dropdown.classList.toggle('open');
            // Close other open dropdowns
            dropdowns.forEach(otherDropdown => {
                if (otherDropdown !== dropdown) {
                    otherDropdown.classList.remove('open');
                }
            });
        });

        // Handle option selection
        list.querySelectorAll('li').forEach(item => {
            item.addEventListener('click', () => {
                const value = item.getAttribute('data-value');
                buttonText.textContent = item.textContent;
                hiddenInput.value = value;
                button.classList.add('selected');
                dropdown.classList.remove('open');
            });
        });

        // Close dropdown when clicking outside
        document.addEventListener('click', (e) => {
            if (!dropdown.contains(e.target) && !button.contains(e.target)) {
                dropdown.classList.remove('open');
            }
        });
    });
});