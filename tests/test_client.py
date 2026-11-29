import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from wps_agent import Client, Error, NoRedirect, credentials, link_id, main


class Tests(unittest.TestCase):
    def response(self, value):
        r = Mock()
        r.__enter__ = Mock(return_value=r)
        r.__exit__ = Mock(return_value=False)
        r.read.return_value = json.dumps(value).encode()
        return r

    def test_links(self):
        for host in ('kdocs.cn', '365.kdocs.cn', 'www.kdocs.cn'):
            self.assertEqual(link_id('https://' + host + '/l/abc?x=1'), 'abc')
        for bad in ('https://evil/l/abc', 'https://kdocs.cn.evil/l/a', 'https://user@kdocs.cn/l/a', 'http://kdocs.cn/l/a', 'https://kdocs.cn/l/a%2fb', 'https://kdocs.cn/l/a#x'):
            with self.subTest(bad=bad), self.assertRaises(Error):
                link_id(bad)

    def test_credentials(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {'AGENT_API_KEY': 'environment'}, clear=True):
            p = Path(d) / 'creds'
            p.write_text('AGENT_API_KEY="explicit"\n')
            self.assertEqual(credentials(p), 'explicit')
            self.assertEqual(credentials(), 'environment')
            for text in ('AGENT_API_KEY=\n', 'AGENT_API_KEY=x\nAGENT_API_KEY=y', 'OTHER=secret', 'AGENT_API_KEY=$(evil)'):
                p.write_text(text)
                with self.assertRaises(Error):
                    credentials(p)

    def test_auth_cache(self):
        c = Client('secret')
        c.opener.open = Mock(return_value=self.response({'result': 'ok', 'data': {'access_token': 'token', 'expires_in': 3600}}))
        self.assertEqual(c.access_token(), 'token')
        self.assertEqual(c.access_token(), 'token')
        self.assertEqual(c.opener.open.call_count, 1)
        req = c.opener.open.call_args.args[0]
        self.assertEqual(json.loads(req.data), {'grant_type': 'api_key', 'api_key': 'secret'})

    def test_auth_invalid(self):
        for result in ({}, {'result': 'ok', 'data': {}}, {'result': 'ok', 'data': {'access_token': 'a\nb', 'expires_in': 5}}):
            c = Client('secret')
            c.opener.open = Mock(return_value=self.response(result))
            with self.assertRaises(Error):
                c.access_token()

    def test_metadata_content(self):
        c = Client('secret')
        c.access_token = Mock(return_value='token')
        c.request = Mock(side_effect=[{'code': 0, 'data': {'drive_id': 1, 'file_id': 'f', 'secret': 'hidden'}}, {'code': 0, 'data': {'plain': 'body'}}])
        meta = c.metadata('abc')
        self.assertNotIn('secret', meta)
        self.assertEqual(c.content(meta, 'plain'), 'body')

    @patch('wps_agent.time.sleep')
    def test_retry_and_permission(self, sleep):
        for status, count in ((429, 3), (503, 3), (401, 1), (403, 1), (302, 1)):
            c = Client('secret')
            c.opener.open = Mock(side_effect=HTTPError('secret', status, 'body', {}, io.BytesIO()))
            with self.assertRaises(Error) as caught:
                c.request('https://openapi.wps.cn', '/v7/test')
            self.assertEqual(c.opener.open.call_count, count)
            self.assertNotIn('secret', str(caught.exception))

    def test_network_and_decode(self):
        for outcome in (URLError('secret'), self.response(['wrong'])):
            c = Client('secret')
            c.opener.open = Mock(side_effect=outcome) if isinstance(outcome, Exception) else Mock(return_value=outcome)
            with self.assertRaises(Error):
                c.request('https://openapi.wps.cn', '/v7/test')

    def test_fallback(self):
        for status in (403, 429, 404):
            c = Client('secret')
            c.access_token = Mock(return_value='token')
            c.request = Mock(side_effect=[Error('safe', status=status), {'code': 0, 'data': {'markdown': 'ok'}}])
            if status in (403, 429):
                with self.assertRaises(Error):
                    c.content({'drive_id': 'd', 'file_id': 'f'}, 'markdown')
                self.assertEqual(c.request.call_count, 1)
            else:
                self.assertEqual(c.content({'drive_id': 'd', 'file_id': 'f'}, 'markdown'), 'ok')
                self.assertEqual(c.request.call_args.args[0], 'https://api.wps.cn')

    def test_redirect_and_destination(self):
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, '', {}, 'https://evil'))
        with self.assertRaises(Error):
            Client('secret').request('https://evil', '/v7/test')

    @patch('wps_agent.time.sleep')
    @patch('wps_agent.time.time', return_value=0)
    def test_retry_after(self, clock, sleep):
        for header, retries in (('3', True), ('Thu, 01 Jan 1970 00:00:05 GMT', True), ('11', False), ('Thu, 01 Jan 1970 00:00:20 GMT', False)):
            c = Client('secret')
            error = HTTPError('safe', 429, 'safe', {'Retry-After': header}, io.BytesIO())
            c.opener.open = Mock(side_effect=[error, self.response({'code': 0})])
            if retries:
                c.request('https://openapi.wps.cn', '/v7/test')
                self.assertEqual(c.opener.open.call_count, 2)
            else:
                with self.assertRaises(Error):
                    c.request('https://openapi.wps.cn', '/v7/test')
                self.assertEqual(c.opener.open.call_count, 1)

    def test_expired_token(self):
        c = Client('secret')
        c.token, c.deadline = 'old', 0
        c.request = Mock(return_value={'result': 'ok', 'data': {'access_token': 'new', 'expires_in': 3600}})
        self.assertEqual(c.access_token(), 'new')
        c.request.assert_called_once()

    def test_no_proxy(self):
        with patch('wps_agent.urllib.request.build_opener') as build:
            Client('secret', no_proxy=True)
            handlers = build.call_args.args
            self.assertTrue(any(getattr(h, 'proxies', None) == {} for h in handlers))

    def test_response_size(self):
        c = Client('secret')
        response = self.response({})
        response.read.return_value = b'x' * (16 * 1024 * 1024 + 1)
        c.opener.open = Mock(return_value=response)
        with self.assertRaisesRegex(Error, 'size limit'):
            c.request('https://openapi.wps.cn', '/v7/test')

    def test_cli_json_success(self):
        with patch.dict(os.environ, {'AGENT_API_KEY': 'secret'}), patch('wps_agent.Client') as client, patch('sys.stdout', new_callable=io.StringIO) as output:
            client.return_value.metadata.return_value = {'schema_version': 1, 'link_id': 'abc', 'drive_id': 'd', 'file_id': 'f'}
            client.return_value.content.return_value = 'body'
            self.assertEqual(main(['docs', 'read', 'abc', '--format', 'json']), 0)
            self.assertEqual(json.loads(output.getvalue())['content'], 'body')

    def test_cli_safe(self):
        with patch.dict(os.environ, {'AGENT_API_KEY': ''}, clear=True), patch('sys.stderr', new_callable=io.StringIO) as err:
            self.assertEqual(main(['auth', 'check']), 3)
            self.assertEqual(json.loads(err.getvalue())['exit_code'], 3)


if __name__ == '__main__':
    unittest.main()
