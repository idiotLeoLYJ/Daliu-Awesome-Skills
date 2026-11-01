"""Offline regressions for failures after HTTP response headers arrive."""
from http.client import IncompleteRead
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from credentials import Credentials
from credits_core import ApiError, CreditsClient, http_transport


class Response:
    code = 200

    def __init__(self, payload=None, error=None):
        self.payload, self.error = payload, error

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        if self.error is not None:
            raise self.error
        return json.dumps(self.payload).encode('utf-8')[:limit]


class TransportFailuresTest(unittest.TestCase):
    def test_travel_read_timeout_preserves_confirmed_checkin(self):
        opener = Mock()
        opener.open.side_effect = [
            Response({'code': 0, 'data': {'active': True, 'today_checked_in': False}}),
            Response({'code': 0, 'data': {'credit': 10}}),
            Response(error=TimeoutError('synthetic response read timeout')),
        ]
        client = CreditsClient(Credentials(access_token='synthetic-access'))
        with patch('credits_core.urllib.request.build_opener', return_value=opener):
            result = client.run()

        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['checkin']['action'], 'claimed')
        self.assertEqual(result['checkin']['credit'], 10)
        self.assertEqual(result['travel']['action'], 'error')
        self.assertEqual(len(result['errors']), 1)

    def test_incomplete_response_body_becomes_api_error(self):
        opener = Mock()
        opener.open.return_value = Response(error=IncompleteRead(b'synthetic-partial', 10))
        with patch('credits_core.urllib.request.build_opener', return_value=opener):
            with self.assertRaises(ApiError) as caught:
                http_transport('GET', 'https://www.workbuddy.cn/synthetic', {}, None)

        self.assertNotIn('synthetic-partial', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
