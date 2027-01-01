"""Shapes the parsed sessions into activity.json, the file the site reads."""

# Bump alongside the site's src/utils/activity when the shape changes.
SCHEMA_VERSION = 1


def activity_export(sessions, generated_at, warnings=()):
    """Sessions oldest first; same-day sessions keep the sheet's order."""
    return {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sessions": [
            {
                "date": s.date.isoformat(),
                "activity": s.activity,
                "seconds": s.seconds,
                "distanceKm": s.distance_km,
            }
            for s in sorted(sessions, key=lambda s: (s.date, s.row))
        ],
        "warnings": list(warnings),
    }
