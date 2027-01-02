"""Offline CLI fixtures: no remote platform, provider, browser, profile or credential."""
import json
from pathlib import Path
import runpy
import sys
from urllib.parse import parse_qs, urlsplit

import pytest


ROOT = Path(__file__).resolve().parents[1] / 'scripts' / 'adapters'


@pytest.fixture
def invoke(tmp_path, monkeypatch):
    original = sys.path[:]
    modules = {site: runpy.run_path(str(ROOT / site / f'research_{site}_{suffix}.py'))
               for site, suffix in [('linkedin', 'jobs'), ('boss', 'jobs'), ('facebook', 'public')]}
    scoped = sys.modules['research_scoped_pages']
    sys.path[:] = original

    def forbidden(*args, **kwargs):
        pytest.fail('unplanned request')

    monkeypatch.setattr('requests.Session.get', forbidden)
    monkeypatch.setattr(scoped.web, 'search', forbidden)
    monkeypatch.setattr(scoped.web, 'read', forbidden)

    def call(site, *args, html=None, search=None, read=None, status=0):
        if html is not None:
            monkeypatch.setattr(scoped.window, 'get', html if callable(html) else lambda url, t: html)
        if search:
            monkeypatch.setattr(scoped.web, 'search', search)
        if read:
            monkeypatch.setattr(scoped.web, 'read', read)
        assert modules[site]['main']([*args, '--timeout', '7', '--output-dir', str(tmp_path)]) == status
        receipt = json.loads((tmp_path / 'result.json').read_text(encoding='utf-8'))
        assert receipt['schema'] == f'research-{site}-public-v1'
        assert receipt['access_mode'] == 'anonymous'
        assert not receipt['complete'] and not receipt['evidence']
        assert receipt['rows_returned'] == len(receipt['items'])
        return receipt

    call.scoped = scoped
    return call


def test_linkedin_listing_union_and_limit(invoke):
    def site(url, timeout):
        assert 0 < timeout <= 3.5
        assert url.startswith('https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?')
        assert parse_qs(urlsplit(url).query) == {'keywords': ['C++'], 'location': ['New York'], 'start': ['0']}
        return '''<li><div class="base-card"><a href="/jobs/view/dev-42/?trk=x"></a>
            <h3 class="base-search-card__title">Engineer</h3><h4>Acme</h4>
            <span class="job-search-card__location">New York</span><time datetime="2026-01-01"></time>
            </div></li><a href="https://example.org/jobs/view/1">outside</a>'''

    def index(query, limit, timeout):
        assert limit == 2 and 'C++ New York' in query and 'site:linkedin.com/jobs/view/' in query
        return [dict(title='spam', url='https://www.linkedin.com.evil.org/jobs/view/42'),
                dict(title='other title', url='https://uk.linkedin.com/jobs/view/42', text='index', salary='USD 100'),
                dict(title='Second', url='https://linkedin.com/jobs/view/43'),
                dict(title='Third', url='https://linkedin.com/jobs/view/44')]

    receipt = invoke('linkedin', '--query', 'C++', '--location', 'New York', '--limit', '2', html=site, search=index)
    assert receipt['action'] == 'search' and receipt['content_scope'] == 'mixed_listing' and receipt['native_rows'] == 1
    assert receipt['unique'] == 3 and receipt['rows_returned'] == 2
    row, second = receipt['items']
    assert row['kind'] == 'search_hit' and row['url'] == 'https://www.linkedin.com/jobs/view/42'
    assert row['sources'] == ['linkedin_html', 'exa_public_index']
    assert row['title'] == 'Engineer' and row['company'] == 'Acme' and row['location'] == 'New York'
    assert row['published_at'] == '2026-01-01' and row['field_sources']['salary'] == 'exa_public_index'
    assert row['alternates']['title'] == [{'via': 'exa_public_index', 'value': 'other title'}]
    assert second['sources'] == ['exa_public_index']


def test_linkedin_structured_detail_and_jina(invoke):
    url = 'https://www.linkedin.com/jobs/view/123'
    html = '''<link rel="canonical" href="/jobs/view/engineer-123"><script type="application/ld+json">invalid</script>
      <script type="application/ld+json">{"@graph":[{"@type":"JobPosting","url":"/jobs/view/456","title":"Other"},
      {"@type":"JobPosting","title":"Software","hiringOrganization":{"name":"Acme"},
      "description":"<p>Build <b>tooling</b></p>","jobLocation":[{"address":{"addressLocality":"Tokyo","addressCountry":"JP"}}],
      "baseSalary":{"currency":"JPY","value":{"minValue":500,"maxValue":700,"unitText":"HOUR"}},
      "employmentType":"FULL_TIME","datePosted":"2026-05-02"}]}</script>
      <li class="description__job-criteria-item"><h3>Seniority level</h3><span class="description__job-criteria-text">Junior</span></li>'''
    receipt = invoke('linkedin', '--url', 'https://uk.linkedin.com/jobs/view/dev-123/?trk=x', html=html,
                     read=lambda target, t: dict(url=target, title='Software', text='Reader page', reader='test'))
    assert receipt['content_scope'] == 'page_text' and receipt['action'] == 'read'
    row, = receipt['items']
    assert row['id'] == row['url'] == url and row['kind'] == 'job' and row['job_id'] == '123'
    assert row['sources'] == ['linkedin_html', 'jina_reader']
    assert row['company'] == row['author'] == 'Acme' and row['location'] == 'Tokyo, JP'
    assert row['text'] == 'Build tooling' and row['alternates']['text'][0]['value'] == 'Reader page'
    assert row['salary'] == 'JPY 500–700 HOUR' and row['seniority'] == 'Junior'
    assert row['employment_type'] == 'FULL_TIME' and row['field_sources']['reader'] == 'jina_reader'


@pytest.mark.parametrize('city,code,keyword', [('深圳市', '101280600', 'Python'), ('101020100', '101020100', 'Python'),
                                               ('小镇', '100010000', 'Python 小镇')])
def test_boss_city_and_unreadable_salary(invoke, city, code, keyword):
    def site(url, timeout):
        assert parse_qs(urlsplit(url).query) == {'city': [code], 'query': [keyword]}
        return '''<li class="job-card-wrapper"><a href="/job_detail/ABC-1.html?abc=01">
          <span class="job-name">开发</span><span class="job-area">深圳·南山</span><span class="salary">&#xe333;K</span>
          <ul class="tag-list"><li>3-5年</li><li>本科</li></ul></a><div class="company-name">企业</div></li>'''
    receipt = invoke('boss', '--query', 'Python', '--city', city, '--source', 'direct', html=site)
    row, = receipt['items']
    assert row['job_id'] == 'ABC-1' and row['salary_encoded'] and 'salary' not in row
    assert row['title'] == '开发' and row['company'] == '企业' and row['city'] == '深圳'
    assert row['education'] == '本科' and row['experience'] == '3-5年'


def test_boss_html_detail(invoke):
    html = '''<div class="job-primary"><h1>架构师</h1><span class="salary">20-30K</span>
    <span class="text-city">深圳</span><span class="text-experiece">5年以上</span><span class="text-degree">硕士</span></div>
    <div class="company-name">甲公司</div><div class="job-sec-text">设计<br>系统</div>'''
    row, = invoke('boss', '--url', 'https://www.zhipin.com/job_detail/ABC.html', '--source', 'direct', html=html)['items']
    assert row['salary'] == '20-30K' and row['salary_encoded'] is False
    assert row['description'] == '设计 系统' and row['company'] == '甲公司'
    assert row['experience'] == '5年以上' and row['education'] == '硕士'


def test_facebook_profile_search_only(invoke):
    html = '''<main><nav><a href="/Spam">Spam</a></nav><a href="/groups/123">group</a>
         <a href="/Name/posts/42">post</a><a href="/reels">reels</a><a href="/Page.Name?ref=x">Page</a>
         <a href="/profile.php?id=42&amp;ref=test">Example</a></main>'''
    receipt = invoke('facebook', '--query', 'Page', html=html,
                     search=lambda *args: [dict(title='Page', url='https://m.facebook.com/page.name/')])
    page, numeric = receipt['items']
    assert page['username'] == 'page.name' and len(page['sources']) == 2 and numeric['profile_id'] == '42'


def test_facebook_public_profile(invoke):
    html = '''<meta property="og:title" content="Example"><meta property="og:description" content="Public news">
              <meta property="og:type" content="profile"><span itemprop="addressLocality">London</span>'''
    receipt = invoke('facebook', '--url', 'https://facebook.com/example', '--source', 'direct', html=html)
    row, = receipt['items']
    assert receipt['action'] == row['kind'] == 'profile' and row['username'] == 'example'
    assert row['title'] == 'Example' and row['text'] == 'Public news' and row['location'] == 'London'


@pytest.mark.parametrize('wall', ['<title>Log in to Facebook</title>', '登录后查看', '安全验证', 'Access denied',
                                  'Sign in to continue', 'Subscribe to continue', '访问过于频繁', 401, 403, 429, 302])
def test_site_refusal_falls_through_to_index(invoke, wall):
    def site(url, timeout):
        if isinstance(wall, int):
            invoke.scoped.window.check(wall)
        return wall
    def index(*args):
        return [dict(title='Fallback Page', url='https://m.facebook.com/page.name/')]
    receipt = invoke('facebook', '--query', 'Example', html=site, search=index, status=0)
    assert receipt['items'] and receipt['items'][0]['sources'] == ['exa_public_index']
    assert len(receipt['attempts']) == 2
    assert receipt['attempts'][0]['status'] == 'blocked' and receipt['attempts'][1]['status'] == 'ok'


def test_partial_keeps_boundary(invoke):
    def refused(*args):
        raise invoke.scoped.web.WebError('http-429', 429)
    receipt = invoke('linkedin', '--query', 'Example', html='<a href="/jobs/view/42">Job</a>', search=refused)
    assert receipt['status'] == 'partial' and receipt['boundary'] and receipt['stop_reason'] == 'HTTP_429'
    assert receipt['items'][0]['sources'] == ['linkedin_html'] and len(receipt['attempts']) == 2


def test_reader_login_preserves_site_detail_only(invoke):
    receipt = invoke('linkedin', '--url', 'https://linkedin.com/jobs/view/42',
                     html='<h1>Dev</h1><div class="description__text">Build tools</div>',
                     read=lambda url, t: dict(url=url, title='Example', text='Sign in to view this job.'))
    row, = receipt['items']
    assert row['text'] == 'Build tools' and row['sources'] == ['linkedin_html']
    assert receipt['boundary'] and receipt['status'] == 'partial' and receipt['stop_reason'] == 'LOGIN_REQUIRED'


def test_do_not_use_different_job(invoke):
    html = '<link rel="canonical" href="/jobs/view/43"><h1>Other</h1><div class="description__text">Wrong JD</div>'
    receipt = invoke('linkedin', '--url', 'https://linkedin.com/jobs/view/42', '--source', 'direct', html=html, status=2)
    assert not receipt['items'] and receipt['stop_reason'] == 'IDENTITY_MISMATCH'


def test_shell_not_a_jd(invoke):
    receipt = invoke('boss', '--url', 'https://zhipin.com/job_detail/X.html', '--source', 'direct',
                     html='<h1>Python</h1><span class="salary">20K</span>', status=2)
    assert not receipt['items'] and receipt['status'] == 'empty'


def test_index_only_no_direct_or_offsite(invoke):
    receipt = invoke('linkedin', '--query', 'test', '--source', 'index',
                     search=lambda *args: [dict(title='other', url='https://example.org/jobs/view/123'),
                                           dict(title='OK', url='https://uk.linkedin.com/jobs/view/123')])
    row, = receipt['items']
    assert row['sources'] == ['exa_public_index'] and row['title'] == 'OK'


@pytest.mark.parametrize('site,url', [('facebook', 'https://www.facebook.com/login'),
                                      ('linkedin', 'https://user@www.linkedin.com/jobs/view/42'),
                                      ('boss', 'https://www.zhipin.com.evil.org/job_detail/Z.html')])
def test_bad_url_no_request(invoke, site, url):
    receipt = invoke(site, '--url', url, status=2)
    assert receipt['stop_reason'] == 'BAD_INPUT' and not receipt['attempts']
