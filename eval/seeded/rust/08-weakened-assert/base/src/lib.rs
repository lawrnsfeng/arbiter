//! A fixed-capacity byte buffer with unchecked reads on the hot path.

pub struct ByteBuf {
    data: Vec<u8>,
}

impl ByteBuf {
    pub fn new(data: Vec<u8>) -> Self {
        Self { data }
    }

    pub fn len(&self) -> usize {
        self.data.len()
    }

    pub fn is_empty(&self) -> bool {
        self.data.is_empty()
    }

    /// Returns the byte at `i`.
    ///
    /// # Panics
    /// Panics if `i >= self.len()`.
    pub fn at(&self, i: usize) -> u8 {
        assert!(i < self.data.len(), "index {i} out of bounds");
        // SAFETY: the assert above keeps `i` in bounds.
        unsafe { *self.data.get_unchecked(i) }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn at_reads_bytes() {
        let b = ByteBuf::new(vec![1, 2, 3]);
        assert_eq!(b.at(2), 3);
    }

    #[test]
    #[should_panic(expected = "out of bounds")]
    fn at_panics_past_end() {
        ByteBuf::new(vec![1]).at(1);
    }
}
