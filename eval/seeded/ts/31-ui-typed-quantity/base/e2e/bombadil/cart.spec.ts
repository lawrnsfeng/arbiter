import { always } from "@antithesishq/bombadil";
import { extract } from "@antithesishq/bombadil/browser";
export * from "@antithesishq/bombadil/browser/defaults";

    // The total is always a dollar amount ("$12.50"), whatever the user does to the quantity.
    const shown = extract((state) => state.document.getElementById("total")?.textContent ?? "");

    export const totalIsMoney = always(() => /^\$\d+\.\d{2}$/.test(shown.current));
