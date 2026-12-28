"""python reports/test_market_open.py -- when the holiday guard runs, waits, or skips."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["market_open.py"]
import market_open as M  # noqa: E402


class Decide(unittest.TestCase):
    def test_normal_open_runs_at_once(self):
        self.assertEqual(M.decide("0900", "0930"), ("open", None))

    def test_no_bars_before_the_delayed_open_waits_instead_of_calling_a_holiday(self):
        self.assertEqual(M.decide("", "0930"), ("wait", "1005"))

    def test_no_bars_after_the_delayed_open_is_a_holiday(self):
        self.assertEqual(M.decide("", "1005"), ("closed", None))
        self.assertEqual(M.decide("", "1540"), ("closed", None))

    def test_delayed_open_waits_until_the_exit_window_has_closed(self):
        self.assertEqual(M.decide("1000", "1005"), ("wait", "1031"))

    def test_delayed_open_runs_once_the_exit_window_has_closed(self):
        self.assertEqual(M.decide("1000", "1031"), ("open", None))
        self.assertEqual(M.decide("1000", "1540"), ("open", None))


class Run(unittest.TestCase):
    def run_day(self, start, answers):
        """Drive the loop on a fake clock; `answers` maps HHMM-from to what KIS says."""
        clock = [M.K._hhmm(start) * 60]
        now = lambda: "%02d%02d" % (clock[0] // 3600, clock[0] % 3600 // 60)

        def sleep(sec):
            clock[0] += sec

        def opened():
            return [v for t, v in answers if t <= now()][-1]
        return M.run(opened, now, sleep), now()

    def test_delayed_day_review_starts_after_1030(self):
        self.assertEqual(self.run_day("0930", [("0000", ""), ("1000", "1000")]), (0, "1031"))

    def test_weekday_holiday_is_skipped(self):
        self.assertEqual(self.run_day("0930", [("0000", "")]), (1, "1005"))

    def test_afternoon_scan_on_a_delayed_day_does_not_wait(self):
        self.assertEqual(self.run_day("1540", [("0000", "1000")]), (0, "1540"))

    def test_no_answer_from_kis_proceeds_after_the_retries(self):
        self.assertEqual(self.run_day("0930", [("0000", None)]), (0, "0932"))


if __name__ == "__main__":
    unittest.main()
