from jobs import Scheduler


def test_ready_jobs_run_in_order():
    s = Scheduler()
    s.enqueue("a")
    s.enqueue("b")
    assert [s.next(), s.next(), s.next()] == ["a", "b", None]


def test_timer_job_waits_for_its_deadline():
    s = Scheduler()
    s.after(10.0, "late")
    s.tick(9.0)
    assert s.next() is None
    s.tick(10.0)
    assert s.next() == "late"
