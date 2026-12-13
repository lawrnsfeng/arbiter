/// Slice bounds [start, end) of one page of `total` items.
/// Contract: page >= 1, size >= 1 => start <= end <= total and end - start <= size.
#[cfg_attr(kani, kani::requires(page >= 1 && size >= 1))]
#[cfg_attr(kani, kani::ensures(|r: &(u32, u32)| r.0 <= r.1 && r.1 <= total && r.1 - r.0 <= size))]
pub fn page_bounds(page: u32, size: u32, total: u32) -> (u32, u32) {
    let start = (page - 1).saturating_mul(size).min(total);
    let end = start.saturating_add(size).min(total);
    (start, end)
}

#[cfg(kani)]
#[kani::proof_for_contract(page_bounds)]
fn check_page_bounds() {
    page_bounds(kani::any(), kani::any(), kani::any());
}
