import json
import os
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from google.cloud import storage

import activity
import publish
import sheet


def run():
    # Read at call time, not import time, so `import main` works without any
    # runtime env (the PR build-check imports it to smoke-test the image).
    sheet_id = os.environ["SHEET_ID"]
    sheet_tab = os.environ.get("SHEET_TAB", "activity")
    stats_bucket = os.environ["STATS_BUCKET"]
    activity_object = os.environ.get("ACTIVITY_OBJECT", "activity.json")

    values = sheet.fetch_rows(sheet_id, sheet_tab)
    sessions, warnings = sheet.parse_rows(values)
    export = activity.activity_export(sessions, generated_at=datetime.now(UTC), warnings=warnings)
    size = publish.publish(storage.Client().bucket(stats_bucket), export, activity_object)

    summary = {"sessions": len(sessions), "warnings": len(warnings), "bytes": size}
    print(f"activity-stats run: {json.dumps(summary)}")
    return summary


class Handler(BaseHTTPRequestHandler):
    # Cloud Scheduler calls this via POST; GET is accepted too so the job
    # can also be triggered by hand (e.g. `curl` with an identity token).
    def do_POST(self):
        self._run()

    def do_GET(self):
        self._run()

    def _run(self):
        try:
            status, body = 200, run()
        except Exception as exc:
            print(f"run failed: {exc}")
            status, body = 500, {"error": str(exc)}

        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):  # noqa: A002 - matches BaseHTTPRequestHandler's signature
        print(f"{self.address_string()} - {format % args}")


def main():
    port = int(os.environ.get("PORT", 8080))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"listening on {port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
