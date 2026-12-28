"""Exit 0 if the given date traded, 1 if it did not. Single source of truth: KIS minute bars
for a liquid index ETF. A calendar would need its own holiday table and would drift.

Only a successful answer with no bars on that date means CLOSED. On a holiday KIS still
answers -- with the previous session's bars -- so a missing answer is a failed request, not a
holiday: kis_scan._get swallows connect timeouts and returns None, which intraday_bars used to
flatten into [] and read as CLOSED (2026-10-01 09:30 skipped the whole review that way).
A failed probe is retried; if it never answers the run proceeds, because a wrongly skipped run
is silent while a wrongly started one fails loudly in the next step.

Some sessions open at 10:00 (CSAT day, first session of the year). At 09:30 such a day looks
exactly like a holiday, so an empty answer before 10:05 waits and asks again instead of
skipping (2026-11-19 lost both the review and the scan). Once the late open is seen, the run
is held until the exit window has closed, because the review scores that window."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                ".claude", "skills", "gapbet"))
import kis_scan as K

PROBES = 3
RETRY_SEC = 60
LATE_OPEN_SEEN = "1005"      # a 10:00 open has printed bars by now


def decide(opened, now):
    """('open' | 'closed' | 'wait', HHMM to wait for) from a session_open() answer."""
    if not opened:
        return ("wait", LATE_OPEN_SEEN) if now < LATE_OPEN_SEEN else ("closed", None)
    end = K.window_end(opened)
    if end > K.window_end(None) and now <= end:
        return "wait", end[:2] + "%02d" % (int(end[2:]) + 1)
    return "open", None


def run(probe, now, sleep):
    """Exit code for the wrappers. probe() -> session_open() answer, now() -> HHMM."""
    failed = 0
    while True:
        try:
            opened = probe()
        except Exception as e:
            print(f"probe: {e}", flush=True)
            opened = None
        if opened is None:
            failed += 1
            if failed >= PROBES:
                print(f"UNKNOWN: no answer after {PROBES} probes -- treating as open")
                return 0
            print(f"probe {failed}: no answer from KIS -- retrying in {RETRY_SEC}s", flush=True)
            sleep(RETRY_SEC)
            continue
        failed = 0
        verdict, until = decide(opened, now())
        if verdict == "wait":
            print(f"open={opened or 'none yet'} -- waiting until {until}", flush=True)
            sleep(max(K._hhmm(until) - K._hhmm(now()), 1) * 60)
            continue
        print(f"{verdict.upper()}: first bar {opened or 'none'}")
        return 0 if verdict == "open" else 1


def main():
    today = time.strftime("%Y%m%d")
    date = (sys.argv[1] if len(sys.argv) > 1 else today).replace("-", "")
    cfg = K._load_cfg()
    tok = K._get_token(cfg) if cfg else None
    if not tok:
        print("UNKNOWN: no KIS credentials -- treating as open")
        return 0                      # never skip a run because auth broke
    # A past date is final, so it is judged as if the day were over.
    now = (lambda: time.strftime("%H%M")) if date == today else (lambda: "2359")
    return run(lambda: K.session_open(cfg, tok, date), now, time.sleep)


if __name__ == "__main__":
    sys.exit(main())
