async function scan() {

    const button = document.getElementById("scanBtn");

    const tbody = document.querySelector(
        "#results tbody"
    );

    button.disabled = true;

    button.textContent = "Scansione in corso...";

    tbody.innerHTML = `
        <tr>
            <td colspan="3">
                Analisi in corso...
            </td>
        </tr>
    `;

    try {

        const response = await fetch("/scan");

        const data = await response.json();

        tbody.innerHTML = "";

        data.forEach(item => {

            const tr = document.createElement("tr");

            tr.className = item.success
                ? "ok"
                : "err";

            tr.innerHTML = `
                    <td>
                        <span class="status-pill">
                            ${item.status}
                        </span>
                    </td>
                <td>
                    <a href="${item.url}" target="_blank">
                        ${escapeHtml(item.domain)}
                    </a>
                </td>

                <td>
                    ${escapeHtml(item.title)}
                </td>
            `;

            tbody.appendChild(tr);
        });

    } catch (err) {

        tbody.innerHTML = `
            <tr class="err">
                <td colspan="3">
                    ${escapeHtml(err.message)}
                </td>
            </tr>
        `;

    } finally {

        button.disabled = false;

        button.textContent = "Avvia scansione";
    }
}


function escapeHtml(text) {

    const div = document.createElement("div");

    div.innerText = text;

    return div.innerHTML;
}


document
    .getElementById("scanBtn")
    .addEventListener("click", scan);