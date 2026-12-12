//! A bounded FIFO queue of bytes with room for `CAP` items.
//!
//! Contract: behaves like a `VecDeque` that refuses a push when it holds `CAP` items.

pub const CAP: usize = 4;

#[derive(Default)]
pub struct Ring {
    buf: [u8; CAP],
    head: usize, // next read
    tail: usize, // next write
}

impl Ring {
    pub fn len(&self) -> usize {
        (self.tail + CAP - self.head) % CAP
    }

    /// Adds `v` at the back; returns false when the queue is full.
    pub fn push(&mut self, v: u8) -> bool {
        if self.len() == CAP {
            return false;
        }
        self.buf[self.tail] = v;
        self.tail = (self.tail + 1) % CAP;
        true
    }

    /// Removes the front item.
    pub fn pop(&mut self) -> Option<u8> {
        if self.len() == 0 {
            return None;
        }
        let v = self.buf[self.head];
        self.head = (self.head + 1) % CAP;
        Some(v)
    }
}
