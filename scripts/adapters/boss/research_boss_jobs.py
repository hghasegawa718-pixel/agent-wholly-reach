"""BOSS detail links from Agent Reach 1.6.3 (MIT). Never infer encoded salaries."""
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'web'))
from research_scoped_pages import job_fields, linked, run, scoped_path, text


# The public jobs page uses a numeric city selector. Unmapped place names
# remain search keywords, not an invented city code or a claimed exact filter.
CITIES = {
    '全国': '100010000', '北京': '101010100', '上海': '101020100', '天津': '101030100',
    '重庆': '101040100', '深圳': '101280600', '广州': '101280100', '杭州': '101210100',
    '成都': '101270100', '武汉': '101200100', '南京': '101190100', '苏州': '101190400',
    '西安': '101110100', '长沙': '101250100', '合肥': '101220100', '郑州': '101180100',
    '厦门': '101230200', '福州': '101230100', '济南': '101120100', '青岛': '101120200',
    '宁波': '101210400', '沈阳': '101070100', '大连': '101070200', '无锡': '101190200',
}


def job_url(url):
    match = re.fullmatch(r'/job_detail/([A-Za-z0-9_-]+)\.html', scoped_path(url, 'zhipin.com'))
    if not match:
        raise ValueError('BAD_INPUT')
    return f'https://www.zhipin.com/job_detail/{match[1]}.html'


def search_url(query, location):
    code = location if re.fullmatch('[0-9]{9}', location) else CITIES.get(location.removesuffix('市'))
    if location and not code:
        query += ' ' + location
    return 'https://www.zhipin.com/web/geek/job?' + urlencode(dict(query=query, city=code or CITIES['全国']))


def _job(url, fields):
    salary = fields.get('salary') or ''
    # Private-use glyphs in custom fonts have no trustworthy numeric meaning.
    if re.search(r'[\ue000-\uf8ff\U000f0000-\U0010ffff\ufffd]', salary):
        fields.pop('salary', None)
        fields['salary_encoded'] = True
    elif salary:
        fields['salary_encoded'] = False
    location = fields.get('location') or ''
    summary = ' · '.join(fields[k] for k in ('salary', 'location', 'experience', 'education') if fields.get(k))
    return dict(fields, url=url, job_id=url.rsplit('/', 1)[1].removesuffix('.html'),
                city=re.split(r'[·•,，-]', location)[0].strip(), author=fields.get('company'),
                text=fields.get('description') or summary)


def listing(page, base):
    for anchor in page.select('a[href*="/job_detail/"]'):
        url = linked(anchor, base, job_url)
        if not url:
            continue
        card = anchor.find_parent(class_=['job-card-wrapper', 'job-card-box', 'job-primary']) or anchor.find_parent('li') or anchor
        fields = dict(title=text(card, '.job-name, .job-title, h3') or anchor.get('title') or anchor.get_text(' ', strip=True),
                      company=text(card, '.company-name, .company-text .name, .boss-name .name'),
                      location=text(card, '.job-area, .job-area-wrapper, .job-location'),
                      salary=text(card, '.salary, .job-salary, .red'),
                      experience=text(card, '.job-experience, .experience'), education=text(card, '.job-degree, .education'))
        for tag in card.select('.tag-list li, .job-info .tag, .job-labels span'):
            label = tag.get_text(' ', strip=True)
            if re.search(r'学历|本科|硕士|博士|大专|高中|中专|初中', label):
                fields['education'] = label
            elif re.search(r'经验|应届|在校|\d+年', label):
                fields['experience'] = label
        yield _job(url, fields)


def detail(page, url):
    fields = job_fields(page, url, job_url)
    html = dict(title=text(page, '.job-banner h1, .job-primary h1, h1, meta[property="og:title"]'),
                salary=text(page, '.job-banner .salary, .job-primary .salary, .salary'),
                company=text(page, '.sider-company .company-info a, .company-info .name, .company-name, .job-company a'),
                location=text(page, '.job-primary .text-city, .text-city, .job-area'),
                experience=text(page, '.text-experiece, .text-experience, .job-experience'),
                education=text(page, '.text-degree, .job-degree'),
                description=text(page, '.job-sec-text, .job-detail .text, .job-description, .job-sec .text'))
    for key, value in html.items():
        if value and not fields.get(key):
            fields[key] = value
    if not fields.get('description'):
        return {}
    return _job(url, fields)


def main(argv=None):
    return run('boss', 'zhipin.com/job_detail/', job_url, 'job', argv,
               search_url=search_url, listing=listing, detail=detail)


if __name__ == '__main__':
    raise SystemExit(main())
