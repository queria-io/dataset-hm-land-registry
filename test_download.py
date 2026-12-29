"""Exercise access decisions without sending network requests."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from urllib.error import HTTPError

import main as pipeline


def denied(code):
    return HTTPError(pipeline.COMPLETE, code, "Denied", {}, None)


class AccessTests(TestCase):
    def setUp(self):
        pipeline.rules.clear()
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "test.csv"
        patcher = patch.object(pipeline, "request")
        self.request = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(pipeline.rules.clear)

    def test_official_csv_after_robots_403(self):
        response = BytesIO(b"data")
        response.headers = {"Content-Length": "4"}
        self.request.side_effect = [denied(403), response]
        pipeline.download(pipeline.COMPLETE, self.path)
        self.assertEqual(self.path.read_bytes(), b"data")
        self.assertEqual(self.request.call_count, 2)
        self.assertFalse(pipeline.rules)

    def test_csv_denial_is_final(self):
        for code in (403, 429):
            self.request.reset_mock()
            self.request.side_effect = [denied(403), denied(code)]
            with self.assertRaises(HTTPError) as caught:
                pipeline.download(pipeline.COMPLETE, self.path)
            self.assertEqual(caught.exception.code, code)
            self.assertEqual(self.request.call_count, 2)
            self.assertFalse(self.path.exists())

    def test_other_files_and_throttling(self):
        for url, code in [(pipeline.BASE + "/other.csv", 403), (pipeline.COMPLETE, 429)]:
            self.request.reset_mock()
            self.request.side_effect = denied(code)
            with self.assertRaises(HTTPError):
                pipeline.download(url, self.path)
            self.assertEqual(self.request.call_count, 1)

    def test_disallow(self):
        self.request.side_effect = [BytesIO(b"User-agent: *\nDisallow: /\n")]
        with self.assertRaises(RuntimeError):
            pipeline.download(pipeline.COMPLETE, self.path)
        self.assertEqual(self.request.call_count, 1)


if __name__ == "__main__":
    main()
