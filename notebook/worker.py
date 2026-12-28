"""Wykonanie jednej operacji AI w tle, bez zamrazania okna.

Watek roboczy NIGDY nie dotyka widgetow Tkinter. Wynik trafia do kolejki,
a glowny watek sprawdza ja co 100 ms przez root.after().
"""

import queue
import threading
from typing import Any, Callable


class BackgroundWorker:
    def __init__(self, root):
        self.root = root
        self.results: queue.Queue = queue.Queue()
        self._busy = False
        self._after_id = None

    @property
    def busy(self) -> bool:
        """True, gdy operacja jeszcze trwa."""
        return self._busy

    def start(
        self,
        work: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[Exception], None],
    ) -> bool:
        """Uruchamia work() w tle. Zwraca False, gdy poprzednia operacja jeszcze trwa."""
        if self._busy:
            return False

        self._busy = True
        threading.Thread(target=self._run, args=(work,), daemon=True).start()
        self._after_id = self.root.after(100, self._check, on_success, on_error)
        return True

    def _run(self, work: Callable[[], Any]) -> None:
        try:
            self.results.put(("ok", work()))
        except Exception as error:
            # Kazdy blad, nawet nieoczekiwany, trafia do GUI zamiast zabic program.
            self.results.put(("error", error))

    def _check(self, on_success, on_error) -> None:
        try:
            status, value = self.results.get_nowait()
        except queue.Empty:
            self._after_id = self.root.after(100, self._check, on_success, on_error)
            return

        self._busy = False
        self._after_id = None
        if status == "ok":
            on_success(value)
        else:
            on_error(value)

    def stop(self) -> None:
        """Anuluje cykliczne sprawdzanie kolejki (przy zamykaniu okna)."""
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self._busy = False
