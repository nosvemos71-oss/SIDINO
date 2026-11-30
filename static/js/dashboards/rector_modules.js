document.addEventListener("DOMContentLoaded", function () 
{
    const table = document.getElementById("moduleTable");
    const search = document.getElementById("moduleSearch");
    const clearSearch = 
    document.getElementById("clearSearch");
    const modal = 
    document.getElementById("moduleModal");
    const form = document.getElementById("moduleForm");
    const openForm = document.getElementById("openModuleForm");
    const closeForm = document.getElementById("closeModuleForm");
    const cancelForm = 
    document.getElementById("cancelModuleForm");
    const visibleRows = document.getElementById("visibleRows");
    if (!table) 
        return;
    const tbody = table.querySelector("tbody");

    function updateCount() {
        const visible = Array.from(tbody.querySelectorAll("tr"))
            .filter(row => row.style.display !== "none").length;
        if (visibleRows) visibleRows.textContent = `Mostrando ${visible} registros`;
    }
    function closeModal() {
        if (modal) modal.classList.remove("show");
    }
    if (openForm && modal) openForm.addEventListener("click", () => modal.classList.add("show"));
    if (closeForm) closeForm.addEventListener("click", closeModal);
    if (cancelForm) cancelForm.addEventListener("click", closeModal);
    if (modal) modal.addEventListener("click", event => { if (event.target === modal) closeModal(); });

    if (search) search.addEventListener("input", function () {
        const value = search.value.toLowerCase().trim();
        tbody.querySelectorAll("tr").forEach(row => {
            row.style.display = row.textContent.toLowerCase().includes(value) ? "" : "none";
        });
        updateCount();
    });
    if (clearSearch) clearSearch.addEventListener("click", function () {
        if (search) search.value = "";
        tbody.querySelectorAll("tr").forEach(row => row.style.display = "");
        updateCount();
    }
);
    if (form && form.querySelector(".errorlist, .module-field-error")) modal.classList.add("show");
    if (window.location.search.includes("edit=") && modal) modal.classList.add("show");
    updateCount();
}
);