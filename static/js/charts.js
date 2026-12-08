// Save an overview chart as PNG (2x), drawn by the browser from its SVG: no server, no
// library, works from file://. After valar. The SVG is sized in percentages, so its copy
// gets the size it has on screen.
document.addEventListener("click", event => {
    const button = event.target.closest("[data-chart-png]");
    if (!button) return;
    const svg = button.closest(".card").querySelector("svg.chart");
    const { width, height } = svg.getBoundingClientRect();
    const copy = svg.cloneNode(true);
    copy.setAttribute("width", width);
    copy.setAttribute("height", height);
    const scale = 2;
    const image = new Image();
    image.onload = () => {
        const canvas = Object.assign(document.createElement("canvas"), { width: width * scale, height: height * scale });
        const context = canvas.getContext("2d");
        context.fillStyle = "#fff";
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.scale(scale, scale);
        context.drawImage(image, 0, 0);
        canvas.toBlob(blob => {
            const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: button.dataset.chartPng });
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href));
        });
    };
    image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(copy));
});
