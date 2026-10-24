"""Wire unit conversion, proactive alerts and a live-clock option into the pipeline."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


rep("import datatrust\n", "import datatrust\nimport proactive\nimport units\n")

# live clock: VEHICLE_NOW wins; VEHICLE_LIVE=1 uses the vehicle's own clock; otherwise the dataset's fixed 'now'
rep('''NOW = (datetime.fromisoformat(os.environ["VEHICLE_NOW"]) if os.environ.get("VEHICLE_NOW")
       else datetime(2026, 10, 12, 8, 0, 0))''', '''NOW = (datetime.fromisoformat(os.environ["VEHICLE_NOW"]) if os.environ.get("VEHICLE_NOW")
       else datetime.now().replace(microsecond=0) if os.environ.get("VEHICLE_LIVE") == "1"
       else datetime(2026, 10, 12, 8, 0, 0))''')

rep('''        yield {"event": "verified", "text": r0["answer"] + suffix, "ms": verified_ms, "result": r0}
        result = dict(r0)
        result.update(verified_answer=r0["answer"] + suffix, verified_ms=verified_ms, ai_used=False)
        if suffix:
            result["answer"] = r0["answer"] + suffix''', '''        sysu = units.system_for(question, getattr(self, "units", units.DEFAULT))
        yield {"event": "verified", "text": units.convert(r0["answer"] + suffix, sysu), "ms": verified_ms, "result": r0}
        result = dict(r0)
        result.update(verified_answer=r0["answer"] + suffix, verified_ms=verified_ms, ai_used=False, units=sysu)
        if suffix:
            result["answer"] = r0["answer"] + suffix''')
rep('''        result["total_ms"] = (time.perf_counter() - T0) * 1000
        yield {"event": "final", "text": result["answer"], "result": result}''', '''        result["answer"] = units.convert(result["answer"], sysu)   # after every safety check, on the final text only
        result["verified_answer"] = units.convert(result["verified_answer"], sysu)
        result["total_ms"] = (time.perf_counter() - T0) * 1000
        yield {"event": "final", "text": result["answer"], "result": result}''')

rep('''    # ------------------------------------------------------------ conversation
    def converse(''', '''    # ------------------------------------------------------------ proactive
    def proactive_alerts(self, since=None, now=None):
        """Conditions worth interrupting for, announced once each (no model, no question needed)."""
        now = now or NOW
        since = since or (now - timedelta(hours=24))
        con = connect()
        try:
            items = proactive.scan(con, self.rule_by_id, since, now)
        finally:
            con.close()
        if not hasattr(self, "_alerts"):
            self._alerts = proactive.Alerts()
        return self._alerts.new(items)

    # ------------------------------------------------------------ conversation
    def converse(''')
p.write_text(s, encoding="utf-8")
print("0x08:", p.read_bytes().count(b"\x08"))
