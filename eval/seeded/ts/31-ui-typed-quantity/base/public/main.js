import { lineTotal, money } from "./price.js";

const UNIT = 1250;
let qty = 1;
const qtyOut = document.getElementById("qty");
const total = document.getElementById("total");

function render() {
  qtyOut.value = String(qty);
  total.value = money(lineTotal(UNIT, qty));
}

document.getElementById("less").addEventListener("click", () => {
  qty = Math.max(1, qty - 1);
  render();
});
document.getElementById("more").addEventListener("click", () => {
  qty += 1;
  render();
});
render();
