"use strict";

const $ = id => document.getElementById(id);

function show(node, text, kind) {
  node.hidden = false;
  node.className = `report ${kind}`;
  node.textContent = text;
}

function download(name, mime, content) {
  const blob = content instanceof Blob ? content : new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.textContent = `Download ${name}`;
  link.className = "primary";
  return { link, url };
}

function pairTable(title, pairing) {
  const rows = pairing.pairs.map(p =>
    `<tr><td>${p.light_index}</td><td>${p.heavy_index}</td><td>${p.distance}</td></tr>`).join("");
  const droppedL = pairing.dropped_light.map(d => `light #${d.index} @ ${d.at.join(",")}`).join("; ") || "none";
  const droppedH = pairing.dropped_heavy.map(d => `heavy #${d.index} @ ${d.at.join(",")}`).join("; ") || "none";
  return `<table class="pairs">
    <caption><strong>${title}</strong> — ${pairing.pairs.length} paired corners</caption>
    <thead><tr><th>Light corner</th><th>Heavy corner</th><th>Distance (px)</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>
  <p class="hint">Let go — ${droppedL}<br>Let go — ${droppedH}</p>`;
}

$("open-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const report = $("open-report");
  show(report, "Opening order…", "info");
  $("open-downloads").hidden = true;
  $("open-downloads").replaceChildren();
  $("svg-preview").hidden = true;
  $("pair-tables").replaceChildren();
  try {
    const response = await fetch("/api/wordmark/open", { method: "POST", body: new FormData(form) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "The order could not be opened.");
    const order = data.order;
    const outer = order.pairings.outer;
    const eye = order.pairings.eye;
    const dropped = outer.dropped_light.length + outer.dropped_heavy.length
      + eye.dropped_light.length + eye.dropped_heavy.length;
    show(report,
      `Order opened and self-verified.\nOuter: ${outer.pairs.length} pairs, eye: ${eye.pairs.length} pairs.`
      + `\nCorners let go: ${dropped}. SVG sha256: ${data.svg_sha256.slice(0, 16)}…`, "ok");

    const svgItem = download(data.svg_filename, "image/svg+xml", data.svg);
    const orderItem = download("wordmark-order.json", "application/json", JSON.stringify(order, null, 2));
    $("open-downloads").append(svgItem.link, orderItem.link);
    $("open-downloads").hidden = false;
    [svgItem.url, orderItem.url].forEach(url => setTimeout(() => URL.revokeObjectURL(url), 60000));

    const preview = $("svg-preview");
    preview.hidden = false;
    preview.innerHTML = data.svg;
    $("pair-tables").innerHTML = pairTable("Outer ring", outer) + pairTable("White eye", eye);
  } catch (error) {
    show(report, error.message, "bad");
  }
});

$("verify-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const report = $("verify-report");
  show(report, "Reopening returned SVG…", "info");
  try {
    const response = await fetch("/api/wordmark/verify", { method: "POST", body: new FormData(form) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "The SVG could not be verified.");
    if (data.valid) {
      show(report,
        `VALID — ${data.reason}\nKeyframes: ${data.keyframes}, sampling: ${data.sampled_steps_per_segment}`
        + ` steps/segment, start rotation outer ${data.start_rotation.outer}, eye ${data.start_rotation.eye}.`,
        "ok");
    } else {
      const lines = [
        `FAILED at stage: ${data.stage}`,
        `progress: ${data.progress === null ? "n/a" : data.progress}`,
        `check: ${data.check || "n/a"}`,
        `reason: ${data.reason}`,
      ];
      if (data.contour) lines.push(`contour: ${data.contour}`);
      if (data.bisect_bounds) lines.push(`first-bad bracket: ${data.bisect_bounds.join(" → ")}`);
      show(report, lines.join("\n"), "bad");
    }
  } catch (error) {
    show(report, error.message, "bad");
  }
});
