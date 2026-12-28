import { always } from "@antithesishq/bombadil";
import { extract } from "@antithesishq/bombadil/browser";
export * from "@antithesishq/bombadil/browser/defaults";

    // The shown count is always a whole number (the defaults add: no uncaught exception, no console error).
    const shown = extract((state) => state.document.getElementById("count")?.textContent ?? "");

    export const countIsWhole = always(() => /^-?\d+$/.test(shown.current));
