// Package ring keeps the most recent values of a stream.
package ring

// Ring is a fixed-size buffer that overwrites its oldest value.
type Ring struct {
	buf  []int
	next int
	n    int
}

// New returns a Ring holding up to size values. It panics if size < 1.
func New(size int) *Ring {
	if size < 1 {
		panic("ring: size must be at least 1")
	}
	return &Ring{buf: make([]int, size)}
}

// Push adds v, dropping the oldest value when the ring is full.
func (r *Ring) Push(v int) {
	r.buf[r.next] = v
	r.next = (r.next + 1) % len(r.buf)
	if r.n < len(r.buf) {
		r.n++
	}
}

// Len reports how many values the ring holds.
func (r *Ring) Len() int { return r.n }
