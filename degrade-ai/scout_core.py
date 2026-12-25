"""Small, dependency-free client for OpenAI-compatible API endpoints."""
import ipaddress
import json
import os
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request


class ScoutError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def base_url(value):
    u = urllib.parse.urlsplit(value.strip())
    if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ScoutError('Use an HTTP(S) base URL without credentials, query or fragment.')
    try:
        _ = u.port
    except ValueError as exc:
        raise ScoutError('Invalid port.') from exc
    path = u.path.rstrip('/')
    if path.endswith(('/chat/completions', '/models')):
        raise ScoutError('Enter the API base URL, not an individual endpoint.')
    return urllib.parse.urlunsplit((u.scheme, u.netloc, path, '', ''))


def is_loopback(url):
    host = urllib.parse.urlsplit(url).hostname
    if host == 'localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Client:
    def __init__(self, url, key='', use_proxy=True, timeout=20, allow_http=False):
        self.url = base_url(url)
        self.key = key.strip()
        if any(c in self.key for c in '\r\n'):
            raise ScoutError('API key must be a single line.')
        if self.key and self.url.startswith('http:') and not is_loopback(self.url) and not allow_http:
            raise ScoutError('Refusing to send a key over unencrypted HTTP to a remote host.')
        self.timeout = timeout
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler() if use_proxy else urllib.request.ProxyHandler({}),
            NoRedirect())

    def redact(self, value):
        return str(value).replace(self.key, '[REDACTED]') if self.key else str(value)

    def open(self, path, body=None):
        headers = {'Accept': 'application/json, text/event-stream', 'User-Agent': 'API-Scout/0.1'}
        if self.key:
            headers['Authorization'] = 'Bearer ' + self.key
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body).encode('utf-8')
        req = urllib.request.Request(self.url + path, data=data, headers=headers)
        try:
            return self.opener.open(req, timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            hints = {400:'Invalid request or incompatible model', 401:'Invalid or missing API key',
                     403:'Permission or regional restriction', 404:'Check base URL / model name',
                     429:'Rate limit or quota', 500:'Provider error', 502:'Gateway error',
                     503:'Service unavailable', 504:'Gateway timeout'}
            hint = 'Redirect blocked (enter the final base URL)' if 300 <= code < 400 else hints.get(code, 'HTTP error')
            raise ScoutError(f'HTTP {code}: {hint}') from None
        except (OSError, ValueError) as exc:
            raise ScoutError(self.redact(exc)) from None

    def models(self):
        with self.open('/models') as response:
            try:
                data = json.loads(response.read(4_000_000))
                return sorted({m['id'] for m in data['data'] if isinstance(m, dict) and isinstance(m.get('id'), str)})
            except (ValueError, TypeError, KeyError) as exc:
                raise ScoutError('Invalid /models response.') from exc

    def chat(self, model, prompt='Reply with a short hello.', stream=True):
        body = {'model': model, 'messages': [{'role':'user','content':prompt}], 'stream':stream}
        start = time.monotonic()
        first = None
        chunks = []
        usage = {}
        done = False
        with self.open('/chat/completions', body) as response:
            ctype = response.headers.get('Content-Type','').lower()
            if stream and 'text/event-stream' in ctype:
                for payload in sse_events(response):
                    if time.monotonic() - start > self.timeout * 3:
                        raise ScoutError('Stream exceeded total time limit.')
                    if payload == '[DONE]':
                        done = True
                        break
                    try:
                        item = json.loads(payload)
                    except ValueError:
                        raise ScoutError('Invalid JSON in SSE stream.') from None
                    if item.get('error'):
                        raise ScoutError('Provider reported a streaming error.')
                    if isinstance(item.get('usage'), dict):
                        usage = item['usage']
                    for choice in item.get('choices') or []:
                        if choice.get('finish_reason') is not None:
                            done = True
                        delta = choice.get('delta') or {}
                        content = delta.get('content')
                        if isinstance(content, str) and content:
                            first = first or time.monotonic()
                            chunks.append(content)
                    if sum(map(len, chunks)) > 100_000:
                        raise ScoutError('Response exceeds 100,000 characters.')
                if not done:
                    raise ScoutError('Stream ended without a completion marker.')
                actual_stream = True
            else:
                try:
                    item = json.loads(response.read(2_000_000))
                    content = item['choices'][0]['message']['content']
                    if not isinstance(content, str):
                        raise TypeError()
                    chunks.append(content)
                    usage = item.get('usage') or {}
                except (ValueError, TypeError, KeyError, IndexError):
                    raise ScoutError('Unexpected chat response format.') from None
                actual_stream = False
        elapsed = time.monotonic() - start
        answer = self.redact(''.join(chunks))
        if not answer.strip():
            raise ScoutError('No visible text returned (model may require a different prompt or API).')
        tokens = usage.get('completion_tokens') if isinstance(usage, dict) else None
        return {'model':model, 'text':answer, 'stream':actual_stream,
                'first_s': None if first is None else first-start, 'total_s':elapsed,
                'chars_per_s':len(''.join(chunks))/elapsed if elapsed else None,
                'completion_tokens':tokens if isinstance(tokens,int) else None}


def sse_events(response):
    lines = []
    for raw in response:
        if len(raw) > 1_000_000:
            raise ScoutError('Oversized SSE line.')
        line = raw.decode('utf-8', errors='strict').rstrip('\r\n')
        if not line:
            if lines:
                yield '\n'.join(lines)
                lines = []
        elif line.startswith('data:'):
            lines.append(line[5:].lstrip(' '))
            if sum(map(len, lines)) > 1_000_000:
                raise ScoutError('Oversized SSE event.')
    if lines:
        yield '\n'.join(lines)


def diagnose(url, timeout=5):
    """Direct DNS/TCP/TLS probes; independent of HTTP proxy routing."""
    u = urllib.parse.urlsplit(base_url(url))
    port = u.port or (443 if u.scheme == 'https' else 80)
    report = []
    proxy = urllib.request.getproxies()
    report.append(('System proxy configured', 'yes' if any(k in proxy for k in ('http','https','all')) else 'no'))
    report.append(('Proxy bypass for target', 'yes' if urllib.request.proxy_bypass(u.hostname) else 'no'))
    start = time.monotonic()
    try:
        info = socket.getaddrinfo(u.hostname, port, type=socket.SOCK_STREAM)
        report.append(('Direct DNS', f'OK ({len(info)} address records, {time.monotonic()-start:.2f}s)'))
    except OSError as exc:
        report.append(('Direct DNS', f'FAIL: {exc}'))
        return report
    try:
        start = time.monotonic()
        with socket.create_connection((u.hostname,port), timeout=timeout) as sock:
            report.append(('Direct TCP',f'OK ({time.monotonic()-start:.2f}s)'))
            if u.scheme == 'https':
                try:
                    with ssl.create_default_context().wrap_socket(sock, server_hostname=u.hostname) as tls:
                        report.append(('Direct TLS', f'OK ({tls.version()})'))
                except OSError as exc:
                    report.append(('Direct TLS',f'FAIL: {exc}'))
    except OSError as exc:
        report.append(('Direct TCP',f'FAIL: {exc}'))
    return report
