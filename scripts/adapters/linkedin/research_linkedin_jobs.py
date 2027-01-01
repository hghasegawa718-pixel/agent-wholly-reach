"""LinkedIn jobs; public URL normalization from Agent Reach 1.6.3 (MIT)."""
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'web'))
from research_scoped_pages import job_fields, linked, run, scoped_path, text


def job_url(url):
    match = re.fullmatch(r'/jobs/view/(?:[^/]+-)?([0-9]+)/?', scoped_path(url, 'linkedin.com'))
    if not match:
        raise ValueError('BAD_INPUT')
    return 'https://www.linkedin.com/jobs/view/' + match[1]


def search_url(query, location):
    # LinkedIn's publicly readable guest job-list endpoint. The main /jobs/search
    # page can answer 429 or a login shell even while these public cards load.
    params = {'keywords': query, 'start': '0'}
    if location:
        params['location'] = location
    return 'https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?' + urlencode(params)


def listing(page, base):
    for anchor in page.select('a[href*="/jobs/view/"]'):
        url = linked(anchor, base, job_url)
        if not url:
            continue
        card = anchor.find_parent(class_=['base-search-card', 'base-card', 'job-search-card']) or anchor.find_parent('li') or anchor
        company = text(card, '.base-search-card__subtitle, .job-card-container__company-name, .company-name, h4')
        location = text(card, '.job-search-card__location, .job-card-container__metadata-item, .location')
        salary = text(card, '.job-search-card__salary-info, .salary')
        posted = card.select_one('time')
        title = text(card, '.base-search-card__title, .job-card-list__title, h3') or anchor.get_text(' ', strip=True)
        yield dict(url=url, job_id=url.rsplit('/', 1)[1], title=title, company=company, author=company,
                   location=location, salary=salary, published_at=posted.get('datetime') if posted else None,
                   text=' · '.join(filter(None, (company, location, salary))))


def detail(page, url):
    fields = job_fields(page, url, job_url)
    posted = page.select_one('time[datetime]')
    html = dict(title=text(page, '.top-card-layout__title, h1, meta[property="og:title"]'),
                location=text(page, '.topcard__flavor--bullet, .job-search-card__location, .job-details-jobs-unified-top-card__primary-description-container .tvm__text'),
                company=text(page, '.topcard__org-name-link, .topcard__flavor a, .job-details-jobs-unified-top-card__company-name'),
                salary=text(page, '.salary-main-rail__data-body, .compensation__salary-range, .salary'),
                published_at=posted['datetime'] if posted else text(page, '.posted-time-ago__text'),
                description=text(page, '.show-more-less-html__markup, .description__text, .jobs-description-content__text, #job-details'))
    for key, value in html.items():
        if value and not fields.get(key):
            fields[key] = value
    labels = {'seniority level': 'seniority', 'employment type': 'employment_type',
              'job function': 'job_function', 'industries': 'industries'}
    for item in page.select('.description__job-criteria-item'):
        key = labels.get(text(item, 'h3, .description__job-criteria-subheader').casefold())
        if key and text(item, '.description__job-criteria-text'):
            fields[key] = text(item, '.description__job-criteria-text')
    return dict(fields, job_id=url.rsplit('/', 1)[1], author=fields.get('company'), text=fields.get('description'))


def main(argv=None):
    return run('linkedin', 'linkedin.com/jobs/view/', job_url, 'job', argv,
               search_url=search_url, listing=listing, detail=detail)


if __name__ == '__main__':
    raise SystemExit(main())
