document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!form.matches(".status-form")) return;
    const button = form.querySelector("button");
    if (button) button.textContent = "Сохраняю...";
});
