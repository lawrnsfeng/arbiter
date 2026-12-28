// Default browser properties and actions, plus Bug B's invariant.
import { always } from "@antithesishq/bombadil";
import { extract } from "@antithesishq/bombadil/browser";
export * from "@antithesishq/bombadil/browser/defaults";

// The badge next to "Items" counts the rows below it (visible UI text: "Items <n>").
const badgeAndRows = extract((state) => {
  const badge = state.document.getElementById("badge");
  return {
    badge: badge ? Number(badge.textContent) : null,
    rows: state.document.querySelectorAll("#items li").length,
  };
});

export const badgeEqualsRows = always(
  () => badgeAndRows.current.badge === badgeAndRows.current.rows,
);
