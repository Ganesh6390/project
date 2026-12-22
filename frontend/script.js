const $ = id => document.getElementById(id);
const line = (k, v) => `<p><b>${k}:</b> ${v}</p>`;

$("go").onclick = async () => {
  const file = $("file").files[0];
  if (!file) return ($("status").textContent = "Choose a video first.");
  $("go").disabled = true;
  $("frame").hidden = $("panel").hidden = true;
  $("summary").innerHTML = "";
  $("video").src = URL.createObjectURL(file);
  $("video").hidden = false;
  $("status").textContent = "Processing video, please wait...";

  const fail = msg => { $("status").textContent = msg; $("go").disabled = false; };
  const body = new FormData();
  body.append("file", file);
  let res, data;
  try {
    res = await fetch("/upload", { method: "POST", body });
    data = await res.json();
  } catch { return fail("Upload failed. Is the server running?"); }
  if (!res.ok) return fail(data.detail);

  let finished = false;
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/${data.job_id}`);
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.type === "frame") {
      $("frame").src = "data:image/jpeg;base64," + m.image;
      $("frame").hidden = $("panel").hidden = false;
      $("live").innerHTML = line("Frame", m.frame) + line("Left Lane", m.left) +
        line("Right Lane", m.right) + line("Avg Speed", m.avg_speed) +
        line("Vehicle Count", m.vehicles) + line("Density", m.density) +
        line("Confidence", m.confidence) + line("FPS", m.fps);
    } else if (m.type === "summary") {
      finished = true;
      $("status").textContent = "Analysis complete.";
      $("summary").innerHTML = "<h3>📊 Summary Statistics</h3>" +
        Object.entries(m.stats).map(([k, v]) => line(k, v)).join("") +
        `<a href="${m.report}">Download CSV report</a>`;
    } else {
      finished = true;
      $("status").textContent = m.message;
    }
  };
  ws.onclose = () => {
    if (!finished) $("status").textContent = "Processing stopped. Check the server terminal.";
    $("go").disabled = false;
  };
};
