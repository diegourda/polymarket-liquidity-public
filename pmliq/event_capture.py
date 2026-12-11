"""Derive one watcher-triggered capture config from the event template.

Standard library only. The generated window starts at the dispatch minute,
so a capture observes the market after the watcher saw a change, never
before it; the change itself happened at an unknown time within the
preceding watcher interval.
"""

import argparse
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path


def band_window(template, now, min_minutes=30):
    """Capture minutes allowed at ``now``; 0 means no capture.

    Without a ``capture_band_utc`` every poll may dispatch a full window at any
    hour. With a band the window runs to the band's end, capped, and is 0 outside it.
    """
    band = template.get("capture_band_utc")
    if not band:
        return template["max_window_minutes"]
    now = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    start, end = (now.replace(hour=int(v[:2]), minute=int(v[3:])) for v in band)
    if not start <= now < end:
        return 0
    minutes = min(
        template["max_window_minutes"], int((end - now).total_seconds() // 60)
    )
    return minutes if minutes >= min_minutes else 0


def derive(template, now, window_minutes, trigger, run_id=None):
    if not 30 <= window_minutes <= template["max_window_minutes"]:
        raise ValueError("Window outside 30..max_window_minutes")
    start = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    end = start + timedelta(minutes=window_minutes)
    config = {
        k: v
        for k, v in template.items()
        if k not in ("pilot_id_prefix", "max_window_minutes", "purpose")
    }
    pilot_id = f"{template['pilot_id_prefix']}-{start:%Y%m%dT%H%MZ}"
    if run_id is not None:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(run_id)):
            raise ValueError("run_id must be filename-safe")
        pilot_id += f"-r{run_id}"
    config.update(
        pilot_id=pilot_id,
        start_utc=f"{start:%Y-%m-%dT%H:%M:%SZ}",
        end_utc=f"{end:%Y-%m-%dT%H:%M:%SZ}",
        window_trigger=trigger,
        window_semantics="starts at dispatch; change time UNKNOWN within prior watch interval",
    )
    return config


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--template", default="configs/event/reward-change.json")
    parser.add_argument("--window-minutes", type=int)
    parser.add_argument(
        "--band-window", action="store_true", help="Print band_window minutes for now"
    )
    parser.add_argument("--trigger", default="manual")
    parser.add_argument("--run-id", help="Unique workflow run id to include in pilot_id")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    template = json.loads(Path(args.template).read_text())
    if args.band_window:
        minutes = band_window(template, datetime.now(timezone.utc))
        print(minutes)
        return minutes
    config = derive(
        template, datetime.now(timezone.utc), args.window_minutes, args.trigger, args.run_id
    )
    Path(args.out).write_text(json.dumps(config, indent=2) + "\n")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a") as f:
            f.write(f"pilot_id={config['pilot_id']}\n")
            f.write(f"monthly_capture_minutes={template['monthly_capture_minutes']}\n")
    print(json.dumps(dict(pilot_id=config["pilot_id"], end_utc=config["end_utc"])))
    return config


if __name__ == "__main__":
    main()
