"""Channel job text over real loopback HTTP; no GitHub or Claude call."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from github_jobs import Issue
from masal_server import DIGEST_COMMAND, ChannelProjectJobs

MAX_JOB = 1600  # Backend/ClaudeChannel/channel.mjs


class ChannelMessage(unittest.TestCase):
    def test_job_text_carries_encoding_safe_digest_command_within_channel_limit(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                out = json.dumps({"id": seen[-1]["id"], "accepted": True}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            def log_message(self, *args):
                pass

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            jobs = ChannelProjectJobs({"FormuLab": {"port": httpd.server_address[1], "repo": "Sekiph82/FormuLab"}},
                                      "t" * 64, issues=None)
            url = "https://github.com/Sekiph82/FormuLab/issues/" + "9" * 9
            jobs.send("FormuLab", Issue(999999999, url, "a" * 64), "f" * 32)
        finally:
            httpd.shutdown()
            httpd.server_close()
        text = seen[0]["text"]
        self.assertIn(f"{DIGEST_COMMAND} {url}\n", text)
        self.assertIn("a" * 64, text)
        self.assertLessEqual(len(text), MAX_JOB)
        self.assertIn("execFileSync('gh'", DIGEST_COMMAND)


if __name__ == "__main__":
    unittest.main()
