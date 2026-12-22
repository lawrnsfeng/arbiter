from flusher.writer import BatchWriter


def test_full_batch_goes_to_sink():
    got: list[list[str]] = []
    w = BatchWriter(got.append, batch=2)
    w.write("a")
    w.write("b")
    w.write("c")
    assert got == [["a", "b"]]


def test_close_flushes_the_rest():
    got: list[list[str]] = []
    w = BatchWriter(got.append, batch=10)
    w.write("a")
    w.close()
    assert got == [["a"]]
