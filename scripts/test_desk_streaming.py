import contextlib
import io
import sys
import threading
import unittest

import desk


class DeskStreamingTests(unittest.TestCase):
    def test_child_output_is_forwarded_before_child_exits(self):
        seen = threading.Event()

        class Capture(io.StringIO):
            def write(self, value):
                result = super().write(value)
                if "child ready" in value:
                    seen.set()
                return result

        output = Capture()
        result = []
        command = [sys.executable, "-c", "import time; print('child ready', flush=True); time.sleep(0.8)"]
        with contextlib.redirect_stdout(output):
            worker = threading.Thread(target=lambda: result.append(desk.stream_command(command, "test")))
            worker.start()
            try:
                self.assertTrue(seen.wait(2))
                self.assertTrue(worker.is_alive())
            finally:
                worker.join(3)
        self.assertEqual(result[0][0], 0)
        self.assertIn("child ready", result[0][1])

    def test_failed_child_output_is_retained(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code, output, _ = desk.stream_command(
                [sys.executable, "-c", "import sys; print('failure detail'); sys.exit(3)"], "test")
        self.assertEqual(code, 3)
        self.assertIn("failure detail", output)


if __name__ == "__main__":
    unittest.main()
