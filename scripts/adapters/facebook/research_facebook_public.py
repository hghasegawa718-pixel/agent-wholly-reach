"""Public Facebook profile pages only; exclude login, group and navigation targets."""
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'web'))
from research_scoped_pages import linked, run, scoped_path, text


_RESERVED = set('login groups watch marketplace settings home share help messages search reel reels checkpoint '
                'logout people posts photos videos events stories friends pages notifications gaming policies privacy '
                'about ads business terms recover register signup public dialog support memories'.split())


def profile_url(url):
    path = scoped_path(url, 'facebook.com').strip('/')
    if path == 'profile.php':
        ids = parse_qs(urlsplit(url).query).get('id', [])
        if len(ids) == 1 and re.fullmatch('[0-9]{1,30}', ids[0]):
            return 'https://www.facebook.com/profile.php?id=' + ids[0]
    elif re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.]{1,79}', path) and not path.lower().endswith('.php'):
        if path.lower() not in _RESERVED:
            return 'https://www.facebook.com/' + path.lower()
    raise ValueError('BAD_INPUT')


def search_url(query, location):
    return 'https://www.facebook.com/search/pages/?' + urlencode({'q': ' '.join(filter(None, (query, location)))})


def _identity(url):
    if 'profile.php?' in url:
        return {'profile_id': url.partition('id=')[2]}
    return {'username': url.rsplit('/', 1)[1]}


def listing(page, base):
    results = page.select_one('[role="main"], main, #search_results') or page
    for anchor in results.select('a[href]'):
        if anchor.find_parent(['nav', 'header', 'footer']) or anchor.find_parent(role='navigation'):
            continue
        url = linked(anchor, base, profile_url)
        title = anchor.get_text(' ', strip=True) or anchor.get('aria-label')
        if url and title:
            card = anchor.find_parent(role='article') or anchor.find_parent(['article', 'li'])
            snippet = card.get_text(' ', strip=True) if card else ''
            yield dict(url=url, title=title, author=title, text=snippet, **_identity(url))


def detail(page, url):
    title = text(page, 'h1, meta[property="og:title"], title')
    description = text(page, '[data-testid="profile_intro_card"], .profile-intro, .bio, '
                             'meta[property="og:description"], meta[name="description"]')
    if not title or not description:
        return {}
    return dict(title=title, author=title, text=description, description=description,
                profile_type=text(page, 'meta[property="og:type"]'),
                location=text(page, '[itemprop="addressLocality"], [data-testid="profile_location"]'),
                **_identity(url))


def main(argv=None):
    return run('facebook', 'facebook.com/', profile_url, 'profile', argv,
               search_url=search_url, listing=listing, detail=detail)


if __name__ == '__main__':
    raise SystemExit(main())
