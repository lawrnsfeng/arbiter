import { always } from "@antithesishq/bombadil";
import { extract } from "@antithesishq/bombadil/browser";
export * from "@antithesishq/bombadil/browser/defaults";

    // The badge next to "Items" always equals the number of rows below it.
    const badgeAndRows = extract((state) => ({
      badge: Number(state.document.getElementById("badge")?.textContent),
      rows: state.document.querySelectorAll("#items li").length,
    }));

    export const badgeEqualsRows = always(() => badgeAndRows.current.badge === badgeAndRows.current.rows);
