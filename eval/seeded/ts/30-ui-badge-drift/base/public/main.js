import { remove, title } from "./list.js";

let fruits = [
  { id: 1, name: "Apple" },
  { id: 2, name: "Banana" },
  { id: 3, name: "Cherry" },
];
let left = fruits.length;
const badge = document.getElementById("badge");
const items = document.getElementById("items");

function renderList() {
  items.innerHTML = fruits
    .map((f) => `<li data-id="${f.id}"><a href="#detail-${f.id}">${f.name}</a> <button class="del" type="button">Delete</button></li>`)
    .join("");
  badge.textContent = String(left);
}

items.addEventListener("click", (e) => {
  if (!e.target.classList.contains("del")) return;
  const li = e.target.closest("li");
  fruits = remove(fruits, Number(li.dataset.id));
  li.remove();
  left -= 1;
  badge.textContent = String(left);
});

function show(hash) {
  const detail = hash.startsWith("#detail-");
  document.getElementById("list-view").hidden = detail;
  document.getElementById("detail-view").hidden = !detail;
  if (detail) document.getElementById("detail-title").textContent = title(fruits, Number(hash.slice(8)));
}

window.addEventListener("hashchange", () => show(location.hash));
renderList();
show(location.hash || "#list");
