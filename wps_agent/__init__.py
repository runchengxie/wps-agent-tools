"""Read-only WPS agent client, using only the Python standard library."""
import argparse
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


class Error(Exception):
    def __init__(self, message, exit_code=4, status=None):
        super().__init__(message)
        self.exit_code, self.status = exit_code, status


def credentials(path=None):
    if path is None and 'AGENT_API_KEY' in os.environ:
        value = os.environ['AGENT_API_KEY'].strip()
    else:
        if path is None:
            root = os.environ.get('CONFIG_ROOT')
            path = Path(root) / 'projects/wps-agent/credentials.env' if root else Path.home() / '.config/wps-agent/credentials.env'
        try:
            text = Path(path).expanduser().read_text(encoding='utf-8')
        except (OSError, ValueError, UnicodeError):
            raise Error('Cannot read credentials.', 3) from None
        values = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            key, sep, value = line.partition('=')
            key, value = key.strip(), value.strip()
            if key != 'AGENT_API_KEY' or not sep or key in values:
                raise Error('Invalid credentials file.', 3)
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[key] = value
        value = values.get('AGENT_API_KEY', '')
    if not value or any(c.isspace() or ord(c) < 32 for c in value) or any(c in value for c in '$`'):
        raise Error('Invalid credentials.', 3)
    return value


def link_id(value):
    if re.fullmatch(r'[A-Za-z0-9_-]+', value):
        return value
    try:
        u = urllib.parse.urlsplit(value)
        match = re.fullmatch(r'/l/([A-Za-z0-9_-]+)/?', u.path)
        if u.scheme != 'https' or u.netloc not in ('kdocs.cn', '365.kdocs.cn', 'www.kdocs.cn') or not match or u.fragment:
            raise ValueError()
        return match[1]
    except ValueError:
        raise Error('Expected an official HTTPS kdocs link or link ID.', 2) from None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, key, no_proxy=False, timeout=20):
        self.key, self.timeout = key, timeout
        handlers = [NoRedirect()]
        if no_proxy:
            handlers.append(urllib.request.ProxyHandler({}))
        self.opener = urllib.request.build_opener(*handlers)
        self.token, self.deadline = None, 0

    def request(self, host, path, payload=None, token=None):
        allowed = ('https://openapi.wps.cn', 'https://api.wps.cn')
        if not ((host in allowed and path.startswith('/v7/') and payload is None) or (host == 'https://account.wps.cn' and path == '/api/authorization/agent/v1/token' and payload is not None)):
            raise Error('Request destination rejected.')
        headers = {'Accept': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers['Content-Type'] = 'application/json'
        for attempt in range(3 if payload is None else 1):
            req = urllib.request.Request(host + path, data=body, headers=headers)
            try:
                with self.opener.open(req, timeout=self.timeout) as response:
                    raw = response.read(16 * 1024 * 1024 + 1)
                if len(raw) > 16 * 1024 * 1024:
                    raise Error('Response exceeds size limit.')
                result = json.loads(raw)
                if not isinstance(result, dict):
                    raise ValueError()
                return result
            except urllib.error.HTTPError as e:
                status = e.code
                e.close()
                retry = status == 429 or 500 <= status <= 599
                if payload is None and retry and attempt < 2:
                    header = e.headers.get('Retry-After', '').strip() if e.headers else ''
                    delay = 2 ** attempt
                    if header:
                        try:
                            if header.isdigit():
                                delay = int(header)
                            else:
                                date = parsedate_to_datetime(header)
                                if date.tzinfo is None:
                                    raise ValueError()
                                delay = max(0, date.timestamp() - time.time())
                        except (ValueError, TypeError, OverflowError):
                            raise Error('Invalid retry timing; retry later.') from None
                    if delay > 10:
                        raise Error('Retry deferred; retry later.')
                    time.sleep(delay)
                    continue
                raise Error('HTTP request rejected.', 3 if status in (401, 403) else 4, status) from None
            except (OSError, ValueError, UnicodeError):
                raise Error('Network or response decoding failure.') from None

    def access_token(self):
        if self.token and time.monotonic() < self.deadline:
            return self.token
        result = self.request('https://account.wps.cn', '/api/authorization/agent/v1/token', {'grant_type': 'api_key', 'api_key': self.key})
        data = result.get('data')
        if result.get('result') != 'ok' or not isinstance(data, dict):
            raise Error('Authentication failed.', 3)
        token, expiry = data.get('access_token'), data.get('expires_in')
        if not isinstance(token, str) or not token or any(ord(c) < 33 or ord(c) > 126 for c in token) or isinstance(expiry, bool) or not isinstance(expiry, (int, float)) or not 0 < expiry < 10**10:
            raise Error('Invalid authentication response.', 3)
        self.token, self.deadline = token, time.monotonic() + max(0, expiry - 30)
        return token

    def metadata(self, link):
        result = self.request('https://openapi.wps.cn', '/v7/links/' + link_id(link) + '/meta', token=self.access_token())
        data = result.get('data')
        if result.get('code') != 0 or not isinstance(data, dict):
            raise Error('Metadata request failed.')
        ids = {}
        for name in ('drive_id', 'file_id'):
            value = data.get(name)
            if isinstance(value, bool) or not isinstance(value, (str, int)) or not re.fullmatch(r'[A-Za-z0-9_-]+', str(value)):
                raise Error('Invalid metadata response.')
            ids[name] = str(value)
        return {'schema_version': 1, 'link_id': link_id(link), **ids}

    def content(self, meta, fmt):
        if fmt not in ('markdown', 'plain'):
            raise Error('Unsupported content format.', 2)
        path = '/v7/drives/{drive_id}/files/{file_id}/content?format='.format(**meta) + fmt
        try:
            result = self.request('https://openapi.wps.cn', path, token=self.access_token())
        except Error as e:
            if e.status not in (404, 405, 501, 502, 503, 504):
                raise
            result = self.request('https://api.wps.cn', path, token=self.access_token())
        data = result.get('data')
        if result.get('code') != 0 or not isinstance(data, dict) or not isinstance(data.get(fmt), str):
            raise Error('Invalid content response.')
        return data[fmt]


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only WPS cloud documents')
    parser.add_argument('--credentials', help='Explicit credentials.env (takes precedence over environment)')
    parser.add_argument('--no-proxy', action='store_true', help='Ignore environment HTTP proxies; does not bypass TUN routing')
    sub = parser.add_subparsers(dest='group', required=True)
    sub.add_parser('auth').add_subparsers(dest='action', required=True).add_parser('check')
    docs = sub.add_parser('docs').add_subparsers(dest='action', required=True)
    docs.add_parser('info').add_argument('url')
    read = docs.add_parser('read')
    read.add_argument('url')
    read.add_argument('--format', choices=('markdown', 'plain', 'json'), default='markdown')
    args = parser.parse_args(argv)
    try:
        if args.group == 'docs':
            link_id(args.url)
        client = Client(credentials(args.credentials), args.no_proxy)
        if args.group == 'auth':
            client.access_token()
            output = {'schema_version': 1, 'authenticated': True}
        else:
            output = client.metadata(args.url)
            if args.action == 'read':
                fmt = 'markdown' if args.format == 'json' else args.format
                text = client.content(output, fmt)
                if args.format != 'json':
                    sys.stdout.write(text)
                    return 0
                output = {**output, 'format': fmt, 'content': text}
        print(json.dumps(output, ensure_ascii=False, sort_keys=True))
        return 0
    except Error as e:
        print(json.dumps({'error': str(e), 'exit_code': e.exit_code}), file=sys.stderr)
        return e.exit_code
    except (BrokenPipeError, KeyboardInterrupt):
        return 5

