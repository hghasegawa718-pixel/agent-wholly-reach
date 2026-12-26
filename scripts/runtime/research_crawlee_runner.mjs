// Crawlee 4 runner for DRL/AWR — CheerioCrawler (HTTP + HTML parsing, no browser).
// Invoked by scripts/runtime/research_crawlee.py with CRAWLEE_ENTRY set to the installed package entry.
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';

const [url, maxPagesS, timeoutS, outPath] = process.argv.slice(2);
const maxPages = Math.max(1, parseInt(maxPagesS || '1', 10));
const timeout = Math.max(1, parseFloat(timeoutS || '30'));
const entry = process.env.CRAWLEE_ENTRY || '';
const rows = [];
let error = null;

try {
    if (!entry) throw new Error('CRAWLEE_ENTRY not set');
    const crawlee = await import(pathToFileURL(entry).href);
    const CheerioCrawler = crawlee.CheerioCrawler;
    if (!CheerioCrawler) throw new Error('CheerioCrawler export missing');
    const crawler = new CheerioCrawler({
        maxRequestsPerCrawl: maxPages,
        maxRequestRetries: 1,
        requestHandlerTimeoutSecs: Math.max(30, Math.ceil(timeout * 2)),
        navigationTimeoutSecs: timeout,
        additionalMimeTypes: ['application/xhtml+xml'],
        requestHandler: async ({ request, response, $, body, enqueueLinks }) => {
            let title = '';
            try { title = $('title').first().text().trim(); } catch { /* ignore */ }
            let text = '';
            try {
                const c = $('body').clone();
                c.find('script,style,noscript,template').remove();
                text = c.text().replace(/\s+/g, ' ').trim();
            } catch { /* ignore */ }
            let raw = '';
            try {
                raw = typeof body === 'string' ? body : (Buffer.isBuffer(body) ? body.toString('utf8') : (body ? String(body) : ''));
            } catch { /* ignore */ }
            rows.push({
                url: request.url,
                status: response ? response.statusCode : 0,
                title,
                text: text.slice(0, 200000),
                text_chars: text.length,
                html_chars: raw.length,
            });
            if (rows.length < maxPages) {
                try { await enqueueLinks({ strategy: 'same-domain' }); } catch { /* link enqueue failure is non-fatal */ }
            }
        },
    });
    await crawler.run([url]);
} catch (e) {
    error = `${e && e.name ? e.name : 'Error'}: ${e && e.message ? e.message : e}`;
}
fs.writeFileSync(outPath, JSON.stringify({ rows, error, finish_reason: error ? 'ERROR' : 'COMPLETED' }), 'utf8');
if (error) process.exitCode = 1;
