"""The one page. It talks to this server only. The key never reaches the browser."""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prescribing</title></head>
<body><main>
<h1>Prescription</h1>
<p>Use a patient reference, not a real name or number. The list below only lists medicines. The prescriber decides.</p>
<label>Patient reference <input id="patient" maxlength="200"></label>
<h2>Find a medicine</h2>
<input id="q" placeholder="Type 2 or more letters" autocomplete="off">
<p id="status" role="status"></p>
<ul id="results"></ul>
<h2>Lines</h2>
<ol id="lines"></ol>
<button id="save">Save prescription</button>
<p id="saved" role="status"></p>
</main>
<script>
const $ = (id) => document.getElementById(id);
const lines = [];
let timer;

$("q").addEventListener("input", () => {
  clearTimeout(timer);
  const q = $("q").value.trim();
  if (q.length < 2) { $("results").replaceChildren(); $("status").textContent = ""; return; }
  timer = setTimeout(() => search(q), 250);
});

async function search(q) {
  $("status").textContent = "Searching...";
  try {
    const res = await fetch("/search?q=" + encodeURIComponent(q));
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "search failed");
    if ($("q").value.trim() !== q) return; // a newer search is on its way
    $("status").textContent = data.items.length ? "" : "No medicine found.";
    $("results").replaceChildren(...data.items.map(row));
  } catch (e) {
    $("status").textContent = "Search is not available now. Try again.";
  }
}

function row(m) {
  const li = document.createElement("li");
  const b = document.createElement("button");
  b.textContent = "Add";
  b.addEventListener("click", () => add(m));
  const text = [m.product_name, m.generic_name, m.strength, m.dosage_form, m.manufacturer].filter(Boolean).join(" | ");
  li.append(b, " ", text); // textContent semantics: nothing from the API is read as HTML
  return li;
}

function add(m) {
  lines.push({ uuid: m.uuid, product_name: m.product_name, dose: "", directions: "" });
  draw();
}

function draw() {
  $("lines").replaceChildren(...lines.map((l, i) => {
    const li = document.createElement("li");
    const field = (key, label) => {
      const input = document.createElement("input");
      input.placeholder = label;
      input.value = l[key];
      input.addEventListener("input", () => { l[key] = input.value; });
      return input;
    };
    const remove = document.createElement("button");
    remove.textContent = "Remove";
    remove.addEventListener("click", () => { lines.splice(i, 1); draw(); });
    li.append(l.product_name, " ", field("dose", "Dose"), " ", field("directions", "Directions"), " ", remove);
    return li;
  }));
}

$("save").addEventListener("click", async () => {
  const res = await fetch("/prescriptions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ patient_ref: $("patient").value, lines }),
  });
  const data = await res.json();
  $("saved").textContent = res.ok ? "Saved as prescription " + data.id + "." : data.error;
  if (res.ok) { lines.length = 0; draw(); }
});
</script></body></html>
"""
