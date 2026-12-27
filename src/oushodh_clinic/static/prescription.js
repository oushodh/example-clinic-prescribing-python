// The page where a prescription is written. It uses this server's own routes only.
const $ = (id) => document.getElementById(id);
const lines = [];

function field(line, name, label, i) {
  const box = document.createElement("div");
  box.className = "field";
  const input = Object.assign(document.createElement("input"), { id: `${name}-${i}`, value: line[name], maxLength: name === "dose" ? 200 : 400, autocomplete: "off" });
  input.oninput = () => (line[name] = input.value);
  box.append(Object.assign(document.createElement("label"), { htmlFor: input.id, textContent: label }), input);
  return box;
}

function draw() {
  $("lines").replaceChildren(
    ...lines.map((line, i) => {
      const box = document.createElement("section");
      box.className = "line";
      const title = Object.assign(document.createElement("h3"), { textContent: line.product_name });
      const remove = Object.assign(document.createElement("button"), { type: "button", className: "second", textContent: "Remove", ariaLabel: `Remove ${line.product_name}` });
      remove.onclick = () => {
        lines.splice(i, 1);
        draw();
      };
      box.append(title, field(line, "dose", "Dose", i), field(line, "directions", "Directions", i), remove);
      return box;
    }),
  );
}

$("search").addEventListener("pick", ({ detail: medicine }) => {
  lines.push({ uuid: medicine.uuid, product_name: medicine.product_name, dose: "", directions: "" });
  $("medicine").value = "";
  draw();
  $(`dose-${lines.length - 1}`).focus();
});

$("save").addEventListener("click", async () => {
  $("save").disabled = true;
  $("error").textContent = "";
  try {
    const res = await fetch("/prescriptions", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ patient_ref: $("ref").value, lines }),
    });
    const body = await res.json();
    if (res.ok) location.href = `/prescriptions/${body.id}`;
    else $("error").textContent = body.error;
  } catch {
    $("error").textContent = "The prescription is not saved. Try again.";
  } finally {
    $("save").disabled = false;
  }
});
