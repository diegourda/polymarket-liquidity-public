"""Actions trigger observations; absent environment values remain unknown."""

import os


def trigger_provenance(env=None):
    env = os.environ if env is None else env
    actions = env.get("GITHUB_ACTIONS") == "true"
    event = env.get("GITHUB_EVENT_NAME") or None if actions else None
    attempt = env.get("GITHUB_RUN_ATTEMPT") if actions else None
    try:
        attempt = int(attempt)
        if attempt < 1:
            attempt = None
    except (ValueError, TypeError):
        attempt = None
    fields = dict(
        trigger_event_name=event,
        trigger_run_id=(env.get("GITHUB_RUN_ID") or None) if actions else None,
        trigger_run_attempt=attempt,
        trigger_schedule=(env.get("PILOT_TRIGGER_SCHEDULE") or None)
        if event == "schedule"
        else None,
        trigger_manual=(event == "workflow_dispatch") if event else None,
    )
    return {
        **fields,
        **{key + "_unknown": value is None for key, value in fields.items()},
    }
