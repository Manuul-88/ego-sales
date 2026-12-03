document.addEventListener("DOMContentLoaded", () => {
    const selector = document.getElementById("toneSelector");
    const box = document.getElementById("whatsappReport");
    const copyBtn = document.getElementById("copyBtn");

    function generarMensaje() {
        if (!box) return;
        const rows = document.querySelectorAll(".rank-row");
        const total = box.dataset.total || "0";
        const conv = box.dataset.conversion || "0";
        const dias = box.dataset.dias || "0";
        const tono = selector ? selector.value : "auto";

        let lista = [];
        let ceros = 0;
        let lider = "";

        rows.forEach((r, i) => {
            const nombre = r.dataset.name;
            const ventas = parseInt(r.dataset.ventas, 10);
            if (i === 0) lider = nombre;
            if (ventas === 0) ceros++;

            let medalla = "🏅";
            if (i === 0 && ventas > 0) medalla = "🥇";
            else if (i === 1 && ventas > 0) medalla = "🥈";
            else if (i === 2 && ventas > 0) medalla = "🥉";
            else if (ventas === 0) medalla = "⚠️";

            lista.push(`${medalla} ${nombre}: ${ventas}`);
        });

        let cierre = "";
        if (tono === "presion" || (tono === "auto" && ceros >= 3)) {
            cierre = `Quedan ${dias} días del concurso y tenemos ${ceros} compañeros en 0. No dejemos toda la carga en unos cuantos; cada cliente es oportunidad para asegurar el premio de la semana.`;
        } else {
            cierre = `⏳ Recta final: quedan ${dias} días para defender el 1er lugar. ${lider} va liderando la semana, pero la tabla sigue abierta. ¡Vamos por más! 💪🍿`;
        }

        box.textContent = `🍿 *RANKING SEMANAL (RECTA FINAL)*\n\n${lista.join("\n")}\n\n🔥 Total semana: ${total} | 📈 Incidencia: ${conv}%\n\n${cierre}`;
    }

    if (selector) selector.addEventListener("change", generarMensaje);
    if (box) generarMensaje();

    if (copyBtn && box) {
        copyBtn.addEventListener("click", () => {
            navigator.clipboard.writeText(box.textContent).then(() => {
                copyBtn.textContent = "¡Copiado!";
                setTimeout(() => copyBtn.textContent = "Copiar Mensaje", 1800);
            });
        });
    }
});