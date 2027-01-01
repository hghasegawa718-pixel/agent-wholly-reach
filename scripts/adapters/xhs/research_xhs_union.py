"""Public Xiaohongshu search, exact note and already loaded comment trees."""
import re
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from bs4 import BeautifulSoup

sys.path[:0]=[str(Path(__file__).parent),str(Path(__file__).resolve().parents[2]/'runtime')]
from research_xhs_ssr_note import extract_state,load_state,parse_note
from research_xhs_search import parse_results
import research_public_window as window

BASE='https://www.xiaohongshu.com'
NOTE=r'[0-9a-f]{24}'


def canonical(nid):
    return BASE+'/explore/'+nid


def query_rows(raw):
    soup=BeautifulSoup(raw,'html.parser')
    out=[]
    for card in soup.select('section.note-item, .search-result-item, [data-note-id]'):
        for anchor in card.select('a[href]'):
            link=urlsplit(anchor['href'])
            if link.netloc and link.netloc!='www.xiaohongshu.com':
                continue
            m=re.fullmatch(rf'/(?:explore|search_result)/({NOTE})/?',link.path)
            if m:
                title=card.select_one('.title,.note-title') or anchor
                author=card.select_one('.author,.name');image=card.select_one('img')
                label=title.get_text(' ',strip=True) or (image.get('alt') if image else '')
                if label:
                    out.append(dict(id=m[1],kind='note',url=canonical(m[1]),title=label,text=label,
                                    author=author.get_text(' ',strip=True) if author else None))
                break
    state=load_state(extract_state(raw)) or {}
    for hit in (state.get('search') or {}).get('feeds') or []:
        note=hit.get('noteCard') or {}
        nid=hit.get('id') or note.get('noteId') or ''
        title=note.get('displayTitle') or note.get('title')
        if title and re.fullmatch(NOTE,nid):
            out.append(dict(id=nid,kind='note',url=canonical(nid),title=title,text=note.get('desc') or title,
                            author=(note.get('user') or {}).get('nickname'),liked_count=(note.get('interactInfo') or {}).get('likedCount')))
    return out


def comments(doc,nid):
    def read(node):
        changes=node.select_one('.content,.comment-content,[data-comment-text]')
        author=node.select_one('.author,.name,.user-name')
        cid=node.get('data-comment-id') or node.get('id','').removeprefix('comment-')
        if not cid or not changes or not changes.get_text(strip=True):
            return None
        return dict(id=cid,kind='comment',text=changes.get_text(' ',strip=True),url=canonical(nid),
                    author=author.get_text(' ',strip=True) if author else None,note_id=nid)
    roots=[]
    for group in doc.select('.parent-comment, .comments-container > .comment-item, [data-root-comment]'):
        root=read(group if group.has_attr('data-comment-id') or 'comment-item' in group.get('class',[]) else group.select_one('.comment-item') or group)
        if not root:
            continue
        replies={}
        for child in group.select('.reply-container .comment-item, .reply-item, [data-reply-id]'):
            reply=read(child)
            if reply and reply['id']!=root['id']:
                replies[reply['id']]=dict(reply,kind='reply',parent_id=root['id'])
        roots.append(dict(root,replies=list(replies.values()),replies_complete=False))
    return roots


def detail(raw,nid,action):
    state=load_state(extract_state(raw)) or {}
    doc=BeautifulSoup(raw,'html.parser')
    detail=(state.get('note') or {}).get('noteDetailMap') or {}
    if detail and nid not in detail:
        raise ValueError('IDENTITY_MISMATCH')
    note=(detail.get(nid) or {}).get('note') or {}
    if note.get('noteId',nid)!=nid:
        raise ValueError('IDENTITY_MISMATCH')
    link=doc.select_one('link[rel=canonical]')
    if link and urlsplit(link.get('href','')).path.rstrip('/').split('/')[-1]!=nid:
        raise ValueError('IDENTITY_MISMATCH')
    if action=='comments':
        return comments(doc,nid)
    if note:
        row=parse_note(state,'',nid)
        row.update(title=note.get('title') or row['title'],text=note.get('desc') or note.get('title'),
                   created_at=note.get('time'),author_id=(note.get('user') or {}).get('userId'),
                   tags=[t['name'] for t in note.get('tagList') or [] if isinstance(t,dict) and t.get('name')],
                   images=[im.get('urlDefault') or im.get('urlPre') for im in note.get('imageList') or [] if im.get('urlDefault') or im.get('urlPre')])
    else:
        title=doc.select_one('#detail-title');text=doc.select_one('#detail-desc')
        if not (title or text):
            return []
        row=dict(id=nid,kind='post',title=title.get_text(strip=True) if title else '',text=text.get_text('\n',strip=True) if text else '')
    return [dict(row,url=canonical(nid))] if row.get('text') or row.get('title') else []


def plan(a):
    if a.action=='search':
        site=BASE+'/search_result/?'+urlencode({'keyword':a.query.strip()})
        index='https://www.so.com/s?'+urlencode({'q':'site:xiaohongshu.com '+a.query.strip()})
        def yahoo(t):
            from research_yahoo_index import search_yahoo
            found=search_yahoo('site:xiaohongshu.com/explore '+a.query.strip(),t,a.limit)
            if found.get('status') in ('blocked','login_required') or found.get('http_status') in (401,403,429):
                raise window.Stop('PLATFORM_BLOCKED')
            out=[]
            for row in found.get('rows') or []:
                parsed=urlsplit(row.get('url') or '')
                m=re.fullmatch(rf'/explore/({NOTE})/?',parsed.path)
                if m and parsed.hostname in ('www.xiaohongshu.com','xiaohongshu.com') and row.get('title'):
                    out.append(dict(id=m[1],kind='note',url=canonical(m[1]),title=row['title'],text=row.get('snippet')))
            return out
        def search_page(t):
            raw=window.get(site,t,a.render)
            rows=query_rows(raw)
            if not rows and '__INITIAL_STATE__' in raw and 'searchContext' in raw:
                raise ValueError('SEARCH_SHELL')
            return rows
        return [('xhs_search_page','site',search_page),
                ('so360_xhs_index','index',lambda t:[dict(r,kind='note',text=r['snippet']) for r in parse_results(window.get(index,t),a.limit)]),
                ('yahoo_public_index','index',yahoo)]
    p=urlsplit(a.url)
    if re.fullmatch(NOTE,a.url):
        nid=a.url
    elif p.scheme=='https' and p.netloc in ('www.xiaohongshu.com','xiaohongshu.com') and (m:=re.fullmatch(rf'/(?:explore|discovery/item|search_result)/({NOTE})/?',p.path)):
        nid=m[1]
    else:
        raise ValueError('BAD_INPUT')
    return [('xhs_note_page','site',lambda t:detail(window.get(canonical(nid),t,a.render),nid,a.action))]


def saved(a,data):
    if a.action=='search' and data.get('schema')=='research-xhs-search-v1' and data.get('query')==a.query:
        return [dict(id=r['id'],kind='note',title=r['title'],text=r.get('snippet'),url=canonical(r['id']),index_only=True)
                for r in data['items'] if re.fullmatch(NOTE,r.get('id',''))]
    if a.action=='read' and data.get('schema')=='research-xhs-ssr-note-v1':
        nid=data.get('note_id','')
        if not re.fullmatch(NOTE,nid) or a.url not in (nid,canonical(nid)):
            return []
        return [dict(id=nid,kind='post',title=r.get('title'),author=r.get('author'),text=r.get('desc') or r.get('text'),
                url=canonical(nid),liked_count=r.get('liked_count'),comment_count=r.get('comment_count'))
                for r in data['notes'] if r.get('id')==nid]
    return []


if __name__=='__main__':
    raise SystemExit(window.run('xiaohongshu',('search','read','comments'),plan,project=saved))
