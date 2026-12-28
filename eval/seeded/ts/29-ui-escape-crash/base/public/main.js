import { Counter } from "./counter.js";

const counter = new Counter();
const out = document.getElementById("count");

function render() {
  out.value = String(counter.value);
}

document.getElementById("plus").addEventListener("click", () => {
  counter.inc();
  render();
});
document.getElementById("minus").addEventListener("click", () => {
  counter.dec();
  render();
});
document.getElementById("undo").addEventListener("click", () => {
  counter.undo();
  render();
});
