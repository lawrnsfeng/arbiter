#![no_main]
//! Structure-aware, differential fuzz target: the fuzzer builds a typed list of operations
//! (via `Arbitrary`), runs it on `Ring` and on a `VecDeque` model, and compares every result.
use libfuzzer_sys::{arbitrary, arbitrary::Arbitrary, fuzz_target};
use ring::{Ring, CAP};
use std::collections::VecDeque;

#[derive(Arbitrary, Debug)]
enum Op {
    Push(u8),
    Pop,
}

fuzz_target!(|ops: Vec<Op>| {
    let (mut ring, mut model) = (Ring::default(), VecDeque::new());
    for op in &ops {
        match *op {
            Op::Push(v) => {
                let fits = model.len() < CAP;
                if fits {
                    model.push_back(v);
                }
                assert_eq!(ring.push(v), fits, "push({v}) after {ops:?}");
            }
            Op::Pop => assert_eq!(ring.pop(), model.pop_front(), "pop after {ops:?}"),
        }
    }
});
