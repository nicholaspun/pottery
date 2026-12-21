// Keep existing bookmarks and filtered links on the short Pages URL.
if (location.protocol !== "file:" && location.pathname.endsWith("/index.html")) {
  history.replaceState(null, "", "./" + location.search + location.hash);
}

const form = document.querySelector("form");
const rows = Array.from(document.querySelectorAll("tbody tr"));
const count = document.querySelector("output");
const empty = document.querySelector("#empty");

function filter() {
  const { body, clay, glaze, stain, percent } = Object.fromEntries(new FormData(form));
  let total = 0;
  for (const row of rows) {
    const data = row.dataset;
    const matchesStains = (!stain && !percent) ||
      Object.entries(JSON.parse(data.stains)).some(([name, amount]) =>
        (!stain || name === stain) && (!percent || amount === Number(percent)));
    row.hidden = !matchesStains || (body && body !== data.body) ||
      (clay && !JSON.parse(data.clays).includes(clay)) ||
      (glaze && glaze !== data.glaze && glaze !== data.glaze.split("@")[0]);
    if (!row.hidden) total++;
  }
  empty.hidden = total > 0;
  count.textContent = total === rows.length ? `${total} pieces` : `${total} of ${rows.length} pieces`;
}

// A fragment keeps filtered links portable between Pages and a local HTML file.
function readFilters() {
  const params = new URLSearchParams(location.hash.slice(1));
  form.reset();
  for (const field of form.querySelectorAll("select")) {
    const value = params.get(field.name);
    if (value && Array.from(field.options).some(option => option.value === value)) {
      field.value = value;
    }
  }
  filter();
}

function updateFilters() {
  const params = new URLSearchParams();
  for (const [key, value] of new FormData(form)) {
    if (value) params.set(key, value);
  }
  const url = new URL(location.href);
  url.hash = params.toString();
  history.replaceState(null, "", url);
  filter();
}

form.hidden = false;
form.addEventListener("change", updateFilters);
form.querySelector("button").onclick = () => {
  form.reset();
  updateFilters();
};
window.addEventListener("hashchange", readFilters);
readFilters();

const toggle = document.querySelector(".switch");
toggle.hidden = false;
const [table, gallery] = toggle.querySelectorAll("button");
for (const button of [table, gallery]) {
  button.onclick = () => {
    document.querySelector("table").classList.toggle("gallery", button === gallery);
    table.setAttribute("aria-pressed", button === table);
    gallery.setAttribute("aria-pressed", button === gallery);
  };
}

const viewer = document.querySelector("dialog");
const image = viewer.querySelector("img");
const flip = viewer.querySelector("#flip");
function show(link) {
  image.src = link.dataset.preview;
  viewer.querySelector("#full").href = link.href;
  image.alt = link.querySelector("img").alt;
  viewer.querySelector("#caption").textContent = image.alt;
  const other = Array.from(link.closest("tr").querySelectorAll(".photo a")).find(a => a !== link);
  flip.hidden = !other;
  if (other) {
    flip.textContent = other.closest(".bottom") ? "View bottom" : "View side";
    flip.onclick = () => show(other);
  }
  if (!viewer.open) viewer.showModal();
}
document.querySelectorAll(".photo a").forEach(link => {
  link.onclick = event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    show(link);
  };
});
viewer.querySelector("#close").onclick = () => viewer.close();
viewer.onclick = event => { if (event.target === viewer) viewer.close(); };
