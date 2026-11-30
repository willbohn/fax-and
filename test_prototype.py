"""Exercise the CLI, paper limits, and ai& wire contract without external inference."""
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

import aiand
import faxand
from paper import render


class Prototype(unittest.TestCase):
    def test_clean_and_damaged(self) -> None:
        with tempfile.TemporaryDirectory() as dest:
            for file, code in [('question', 0), ('degraded', 2)]:
                cmd = [sys.executable, 'faxand.py', f'fixtures/{file}.png', '--out', dest]
                result = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, code, result.stderr)
                run = Path(result.stdout.splitlines()[0])
                text = (run / 'extracted.txt').read_text()
                if code == 0:
                    self.assertEqual(text.strip(), Path('fixtures/question.txt').read_text().strip())
                    pdf = run / 'answer-mock.pdf'
                    body = subprocess.check_output(['pdftotext', '-layout', pdf, '-'], text=True)
                    for part in ['回答例（模擬）', '机は4列', '1 / 1']:
                        self.assertIn(part, body)
                    fonts = subprocess.check_output(['pdffonts', pdf], text=True)
                    self.assertRegex(fonts, r'BIZUDGothic.*yes\s+yes\s+yes')
                else:
                    self.assertNotIn('12', text)
                    self.assertEqual(list(run.glob('*.pdf')), [])

    def test_damaged_never_sent(self) -> None:
        with tempfile.TemporaryDirectory() as dest, patch.object(aiand, 'live') as live, patch.object(
            sys, 'argv', ['faxand', 'fixtures/degraded.png', '--live-model', 'test', '--out', dest]
        ):
            self.assertEqual(faxand.main(), 2)
            live.assert_not_called()

    def test_ocr_only_never_answers(self) -> None:
        with tempfile.TemporaryDirectory() as dest, patch.object(aiand, 'live') as live, patch.object(
            sys, 'argv', ['faxand', 'fixtures/degraded.png', '--ocr-only', '--out', dest]
        ):
            self.assertEqual(faxand.main(), 0)
            self.assertEqual([p.name for p in Path(dest).glob('run-*/*')], ['extracted.txt'])
            live.assert_not_called()

    def test_non_png(self) -> None:
        with self.assertRaisesRegex(ValueError, 'Unreadable PNG'):
            faxand.extract(Path('fixtures/question.txt'))

    def test_missing_credential(self) -> None:
        with patch.dict(os.environ, FAXAND_AIAND_KEY=''), self.assertRaisesRegex(ValueError, 'credential'):
            aiand.live('test', 'テスト')

    def test_page_limits(self) -> None:
        with tempfile.TemporaryDirectory() as dest:
            pdf = Path(dest) / 'two.pdf'
            pdf.write_bytes(render(('段落\n' * 24) + '最終行', True))
            pages = subprocess.check_output(['pdftotext', '-layout', pdf, '-'], text=True).split('\f')
            self.assertIn('1 / 2', pages[0])
            self.assertIn('最終行', pages[1])
            self.assertIn('2 / 2', pages[1])
        with self.assertRaisesRegex(ValueError, 'two pages'):
            render('本文\n' * 48, True)
        with self.assertRaisesRegex(ValueError, 'Unsupported'):
            render('\x00', True)

    def test_loopback_contract_and_errors(self) -> None:
        complete = {'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '模擬'}}]}
        captured: list[tuple[str, str | None, bytes]] = []

        class Fake(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                captured.append((self.path, self.headers.get('Authorization'),
                                 self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        cases = [(200, json.dumps(complete).encode()), (302, b''), (429, b'private detail'),
                 (200, b'not json'), (200, b'0' * 32769),
                 (200, json.dumps(complete).replace('stop', 'length').encode())]
        for idx, (status, body) in enumerate(cases):
            with self.subTest(idx=idx), HTTPServer(('127.0.0.1', 0), Fake) as server:
                server.timeout = 2
                thread = Thread(target=server.handle_request)
                thread.start()
                try:
                    with closing(HTTPConnection('127.0.0.1', server.server_port, timeout=3)) as conn:
                        if idx == 0:
                            self.assertEqual(aiand.request(conn, 'test', '質問', 'fake-only'), '模擬')
                        else:
                            with self.assertRaises(ValueError) as err:
                                aiand.request(conn, 'test', '質問', 'fake-only')
                            self.assertNotIn('private detail', str(err.exception))
                            self.assertNotIn('fake-only', str(err.exception))
                finally:
                    thread.join()
            path, auth, raw = captured[idx]
            self.assertEqual((path, auth), ('/v1/chat/completions', 'Bearer fake-only'))
            payload = json.loads(raw)
            self.assertEqual(set(payload), {'messages', 'model', 'max_completion_tokens'})
            self.assertEqual(payload['messages'][-1], {'role': 'user', 'content': '質問'})
            self.assertEqual((payload['model'], payload['max_completion_tokens']), ('test', 512))
