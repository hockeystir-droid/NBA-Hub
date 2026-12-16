"""Date helpers. NBA 'game dates' are Eastern Time, but feeds give UTC."""
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")

def et_date(start_utc):
    """'2026-12-02T00:00:00Z' -> '2026-12-01' (the date the game was played in ET). '' if unparseable."""
    if not start_utc:
        return ""
    try:
        dt = datetime.fromisoformat(str(start_utc).replace("Z", "+00:00"))
    except ValueError:
        return str(start_utc)[:10]
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(ET).date().isoformat()
