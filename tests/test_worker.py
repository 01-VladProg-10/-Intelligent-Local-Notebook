"""Testy watku roboczego: wynik i blad wracaja do glownego watku."""

import threading
import time
import tkinter as tk
import unittest

from notebook.worker import BackgroundWorker


class BackgroundWorkerTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("Brak srodowiska graficznego dla Tkinter")
        self.root.withdraw()
        self.worker = BackgroundWorker(self.root)

    def tearDown(self):
        self.worker.stop()
        self.root.destroy()

    def wait_until_done(self, timeout=2):
        deadline = time.time() + timeout
        while self.worker.busy and time.time() < deadline:
            self.root.update()
            time.sleep(0.02)
        self.assertFalse(self.worker.busy)

    def test_success_callback_gets_result(self):
        received = []
        started = self.worker.start(lambda: "gotowe", received.append, lambda e: received.append(e))
        self.assertTrue(started)
        self.wait_until_done()
        self.assertEqual(received, ["gotowe"])

    def test_error_callback_gets_exception(self):
        errors = []

        def fail():
            raise RuntimeError("awaria")

        self.worker.start(fail, lambda v: None, errors.append)
        self.wait_until_done()
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], RuntimeError)

    def test_second_start_is_rejected_while_busy(self):
        release = threading.Event()
        self.worker.start(lambda: release.wait(2), lambda v: None, lambda e: None)
        self.assertTrue(self.worker.busy)
        self.assertFalse(self.worker.start(lambda: "x", lambda v: None, lambda e: None))
        release.set()
        self.wait_until_done()

    def test_work_runs_on_another_thread(self):
        threads = []

        def work():
            threads.append(threading.current_thread().ident)
            return "ok"

        self.worker.start(work, lambda v: None, lambda e: None)
        self.wait_until_done()
        self.assertEqual(len(threads), 1)
        self.assertNotEqual(threads[0], threading.current_thread().ident)


if __name__ == "__main__":
    unittest.main()
