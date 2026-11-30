"""One text-only ai& request; no redirects, retries, proxy or tool execution."""
import http.client
import json
import os
import re
import signal
from contextlib import closing


def request(conn: http.client.HTTPConnection, model: str, text: str, key: str) -> str:
    if not re.fullmatch(r'[A-Za-z0-9._/-]{1,160}', model):
        raise ValueError('Invalid ai& model identifier.')
    if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        raise ValueError('Missing or invalid injected ai& credential.')
    body = json.dumps({'model': model, 'max_completion_tokens': 512, 'messages': [
        {'role': 'system', 'content': '質問には日本語の短い平文で答えてください。不明な数値を推測しないでください。'},
        {'role': 'user', 'content': text}]})
    conn.request('POST', '/v1/chat/completions', body, {'Authorization': 'Bearer ' + key,
                 'Content-Type': 'application/json'})
    with conn.getresponse() as response:
        if response.status != 200:
            raise ValueError(f'ai& returned HTTP {response.status}; not retried.')
        raw = response.read(32769)
    if len(raw) > 32768:
        raise ValueError('Oversized ai& response.')
    try:
        choice = json.loads(raw)['choices'][0]
        msg = choice['message']
        answer = msg['content']
        if (choice['finish_reason'] != 'stop' or msg['role'] != 'assistant' or msg.get('tool_calls')
                or not isinstance(answer, str) or not answer.strip() or len(answer) > 2400):
            raise ValueError
    except (IndexError, KeyError, TypeError, ValueError, RecursionError, AttributeError):
        raise ValueError('No complete usable ai& answer.') from None
    return answer.strip()


def live(model: str, text: str) -> str:
    # Linux CLI main thread: a wall deadline also covers DNS and slow trickles.
    def expired(_signum: int, _frame: object) -> None:
        raise TimeoutError

    prev = signal.signal(signal.SIGALRM, expired)
    signal.alarm(25)
    try:
        with closing(http.client.HTTPSConnection('api.aiand.com', timeout=15)) as conn:
            return request(conn, model, text, os.environ.get('FAXAND_AIAND_KEY', ''))
    except (OSError, http.client.HTTPException):
        raise ValueError('ai& connection failed or timed out; not retried.') from None
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prev)
