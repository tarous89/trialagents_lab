"""Signed-out release check. Run explicitly, separate from offline package tests."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.request import build_opener, HTTPRedirectHandler
from urllib.error import HTTPError


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.visible = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip = True
        if tag == 'input' and dict(attrs).get('type') == 'password':
            raise ValueError('sign-in form')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.visible.append(data)


def check(path):
    try:
        with build_opener(NoRedirect).open('https://lab.trialagents.com/' + path, timeout=15) as res:
            if res.status != 200 or res.headers.get_content_type() != 'text/html':
                raise ValueError(f'{res.status} {res.headers.get_content_type()}')
            page = Page()
            page.feed(res.read(2_000_000).decode('utf-8'))
            page.close()
            text = ' '.join(' '.join(page.visible).lower().split())
            if 'lab' not in text or 'trialagents' not in text or 'page not found' in text:
                raise ValueError('missing Lab content')
            return text, '200 HTML'
    except HTTPError as exc:
        return None, f'HTTP {exc.code}'
    except (OSError, ValueError) as exc:
        return None, str(exc)


if __name__ == '__main__':
    paths = ['about', 'connectors', 'support', 'privacy', 'terms']
    seen = set()
    with ThreadPoolExecutor(max_workers=5) as pool:
        for path, (content, status) in zip(paths, pool.map(check, paths)):
            if content and content in seen:
                status = 'duplicate page'
            elif content:
                seen.add(content)
            print('/' + path, status)
    if len(seen) != len(paths):
        raise SystemExit('Hold submission until all five public pages pass.')
