#!/usr/bin/env python3
"""distill-yourself: hand over your work, including the AI part.

Subcommands
  ai-inventory [--root DIR]       list your Claude Code memory, instruction files, skills, plugins and sessions (names and counts only)
  scan   SRC                      list files that look like secrets or should not be shared (never prints values)
  build  SRC --name N [options]   convert every file to searchable text, mask numbers, write a plugin folder
  pack   PLUGIN_DIR               check the folder and zip it into N.plugin

Optional converters (install what your documents need):
  pip install python-docx openpyxl python-pptx pymupdf pillow
"""
import argparse, base64, collections, datetime, email, fnmatch, hashlib, html, io, json, os, re, sys, urllib.parse, zipfile, zlib
from email import policy
import xml.etree.ElementTree as ET

# ---------------------------------------------------------------- exclusions & secrets

DEFAULT_EXCLUDES = [
    '.env', '.env.*', '*.key', '*.p12', '*.pfx', '*.jks', '*.keystore', 'id_rsa*', 'id_ed25519*',
    '*credential*', '*accesskey*', '*access_key*', '*secret*', '*password*', '*.kdbx',
    '.git/*', '*/.git/*', '.DS_Store', 'Thumbs.db', '~$*',
]

SECRET_PATTERNS = [
    ('private key', re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----')),
    ('AWS access key', re.compile(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b')),
    ('API token', re.compile(r'\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|xox[abpr]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,})')),
    ('bearer token', re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}=*')),
    ('password / secret assignment', re.compile(r'(?i)(\b(?:password|passwd|pwd|secret|api[_-]?key|client[_-]?secret|access[_-]?token)\b["\']?\s*[:=]\s*["\']?)(?!\[REDACTED\])[^\s"\'<>]{6,}')),
]

def is_excluded(rel, patterns):
    low = rel.lower()
    name = low.rsplit('/', 1)[-1]
    return any(fnmatch.fnmatch(name, p.lower()) or fnmatch.fnmatch(low, p.lower()) for p in patterns)

KEY_BLOCK = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)', re.S)

def redact_secrets(t):
    t, n = KEY_BLOCK.subn('[REDACTED PRIVATE KEY]', t)
    for kind, p in SECRET_PATTERNS:
        if kind == 'private key':
            continue
        repl = (lambda m: m.group(1) + '[REDACTED]') if p.groups else '[REDACTED]'
        t, k = p.subn(repl, t); n += k
    return t, n

# ---------------------------------------------------------------- number masking

def keep_tail(s, n):
    digits = sum(c.isdigit() for c in s); out = []; cnt = 0
    for c in s:
        if c.isdigit():
            cnt += 1; out.append(c if cnt > digits - n else 'X')
        else:
            out.append(c)
    return ''.join(out)

MASK_RULES = [
    # NZ-style bank account 01-2345-6789012-00
    (re.compile(r'\b\d{2}-\d{4}-\d{7}-\d{2,3}\b'), lambda m: keep_tail(m.group(0), 3)),
    # AU-style BSB + account 123-456 12345678
    (re.compile(r'\b(\d{3}-\d{3})(\s*[,/ ]?\s*)(\d{5,10})\b'), lambda m: m.group(1) + m.group(2) + keep_tail(m.group(3), 3)),
    # IBAN
    (re.compile(r'\b([A-Z]{2}\d{2})([A-Z0-9]{4}\d{7,}[A-Z0-9]{0,16})\b'), lambda m: m.group(1) + keep_tail(m.group(2), 4)),
    # card numbers and other long digit runs (13-19 digits, spaces/dashes allowed)
    (re.compile(r'(?<![\w.])(?:\d[ -]?){12,18}\d(?![\w.])'), lambda m: keep_tail(m.group(0), 4)),
    # labelled account numbers
    (re.compile(r'(?i)((?:account[_ ]?(?:no|number|num)|accountNumber|acctNo|bankAccount|账号|卡号)["\']?\s*[:=：]\s*["\']?)(\d[\d -]{4,}\d)'),
     lambda m: m.group(1) + keep_tail(m.group(2), 3)),
]

def mask_numbers(t):
    n = 0
    for p, fn in MASK_RULES:
        t, k = p.subn(fn, t); n += k
    return t, n

# ---------------------------------------------------------------- ASCII-safe paths (plugin installers reject other names)

OK_SEG = re.compile(r'^[A-Za-z0-9._-]+$')

def safe_seg(seg):
    if OK_SEG.match(seg) and not seg.startswith('.'):
        return seg
    stem, ext = os.path.splitext(seg)
    if not re.match(r'^\.[A-Za-z0-9]{1,6}$', ext):
        stem, ext = seg, ''
    s = re.sub(r'[^A-Za-z0-9._-]+', '-', stem).strip('-.')[:40] or 'f'
    return f"{s}-{hashlib.md5(seg.encode('utf-8')).hexdigest()[:6]}{ext}"

def safe_path(rel):
    return '/'.join(safe_seg(s) for s in rel.split('/'))

# ---------------------------------------------------------------- converters

IMG_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'}
CODE_EXT = {'.py': 'python', '.js': 'javascript', '.ts': 'typescript', '.sh': 'bash', '.ps1': 'powershell',
            '.sql': 'sql', '.yaml': 'yaml', '.yml': 'yaml', '.json': 'json', '.csv': 'csv', '.xml': 'xml'}

def decode(b):
    for enc in ('utf-8-sig', 'utf-8', 'gb18030', 'cp1252'):
        try:
            return b.decode(enc)
        except Exception:
            pass
    return b.decode('utf-8', 'replace')

def looks_binary(b):
    return b'\x00' in b[:2048]

def html_to_text(s):
    s = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', s)
    s = re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|h[1-6]|table)>', '\n', s)
    s = re.sub(r'(?i)<li[^>]*>', '- ', s)
    s = re.sub(r'(?i)</t[dh]>', ' | ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    s = html.unescape(s)
    s = re.sub(r'[ \t\xa0]+', ' ', s)
    return re.sub(r'\n\s*\n+', '\n\n', s).strip()

DATA_URI = re.compile(r'data:image/(png|jpe?g|gif|webp);base64,([A-Za-z0-9+/=\s]+)')

class Converter:
    def __init__(self):
        self.texts = []    # (rel, text, note)
        self.images = []   # (rel, caption_suffix, bytes)
        self.missing = set()

    def _pull_data_images(self, txt, rel):
        n = [0]
        def rep(m):
            n[0] += 1
            try:
                self.images.append((rel, f'embedded-{n[0]}', base64.b64decode(re.sub(r'\s', '', m.group(2)))))
            except Exception:
                pass
            return f'[embedded image {n[0]}]'
        return DATA_URI.sub(rep, txt)

    def _need(self, mod, pkg):
        try:
            return __import__(mod)
        except ImportError:
            self.missing.add(pkg)
            return None

    def docx(self, b, rel):
        docx = self._need('docx', 'python-docx')
        if not docx:
            return None
        import docx.table, docx.text.paragraph
        d = docx.Document(io.BytesIO(b)); out = []
        for child in d.element.body.iterchildren():
            tag = child.tag.split('}')[-1]
            if tag == 'p':
                p = docx.text.paragraph.Paragraph(child, d); t = p.text.strip()
                if not t:
                    continue
                st = (p.style.name or '').lower() if p.style is not None else ''
                if st.startswith('heading'):
                    lv = re.findall(r'\d', st); lv = int(lv[0]) if lv else 2
                    out.append('#' * min(lv + 1, 6) + ' ' + t)
                elif 'list' in st:
                    out.append('- ' + t)
                else:
                    out.append(t)
            elif tag == 'tbl':
                tb = docx.table.Table(child, d)
                rows = ['| ' + ' | '.join(c.text.replace('\n', ' ').replace('|', '/').strip() for c in r.cells) + ' |' for r in tb.rows]
                if rows:
                    rows.insert(1, '|' + ' --- |' * (rows[0].count('|') - 1))
                    out.append('\n'.join(rows))
        n = 0
        for r in d.part.rels.values():
            if 'image' in r.reltype:
                n += 1; self.images.append((rel, f'image-{n}', r.target_part.blob))
        return '\n\n'.join(out)

    def xlsx(self, b):
        openpyxl = self._need('openpyxl', 'openpyxl')
        if not openpyxl:
            return None
        wb = openpyxl.load_workbook(io.BytesIO(b), data_only=True, read_only=True); out = []
        for ws in wb.worksheets:
            rows = []
            for r in ws.iter_rows(values_only=True):
                vals = ['' if v is None else str(v).replace('\n', ' ').replace('|', '/').strip() for v in r]
                while vals and vals[-1] == '':
                    vals.pop()
                if any(vals):
                    rows.append(vals)
            if not rows:
                continue
            w = max(len(r) for r in rows)
            lines = []
            for i, r in enumerate(rows):
                lines.append('| ' + ' | '.join(r + [''] * (w - len(r))) + ' |')
                if i == 0:
                    lines.append('|' + ' --- |' * w)
            out.append(f'### Sheet: {ws.title} ({len(rows)} rows)\n\n' + '\n'.join(lines))
        return '\n\n'.join(out)

    def pptx(self, b, rel):
        if not self._need('pptx', 'python-pptx'):
            return None
        import pptx
        pr = pptx.Presentation(io.BytesIO(b)); out = []; n = 0
        for i, s in enumerate(pr.slides, 1):
            out.append(f'### Slide {i}')
            for sh in s.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip():
                    out.append(sh.text_frame.text.strip())
                if sh.shape_type == 13:
                    n += 1; self.images.append((rel, f'slide{i}-image{n}', sh.image.blob))
            if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip():
                out.append('Notes: ' + s.notes_slide.notes_text_frame.text.strip())
        return '\n\n'.join(out)

    def pdf(self, b, rel):
        fitz = self._need('fitz', 'pymupdf')
        if not fitz:
            return None
        doc = fitz.open(stream=b, filetype='pdf')
        pages = [p.get_text('text') for p in doc]
        if sum(len(p.strip()) for p in pages) < 30 * max(1, len(pages)):
            for i, pg in enumerate(doc, 1):   # scanned PDF: keep pages as images
                self.images.append((rel, f'page{i}', pg.get_pixmap(dpi=100).tobytes('png')))
            return f'(Scanned PDF, {len(pages)} pages. Text could not be extracted; the pages are kept as images.)'
        out = []
        for i, p in enumerate(pages, 1):
            p = re.sub(r'\n\s*\n+', '\n\n', p).strip()
            if p:
                out.append(f'[Page {i}]\n{p}')
        for i, pg in enumerate(doc, 1):
            if len(pages[i - 1].strip()) < 200 and pg.get_images():
                self.images.append((rel, f'page{i}', pg.get_pixmap(dpi=110).tobytes('png')))
        return '\n\n'.join(out)

    def drawio(self, b):
        root = ET.fromstring(decode(b)); out = []
        diagrams = root.findall('.//diagram') if root.tag != 'mxGraphModel' else [None]
        for dg in diagrams:
            name = '' if dg is None else dg.get('name', '')
            model = root if dg is None else dg.find('mxGraphModel')
            if model is None:
                raw = (dg.text or '').strip()
                try:
                    model = ET.fromstring(urllib.parse.unquote(zlib.decompress(base64.b64decode(raw), -15).decode('utf-8')))
                except Exception:
                    continue
            cells = {c.get('id'): c for c in model.iter('mxCell')}
            for o in model.iter():
                if o.tag in ('object', 'UserObject'):
                    mc = o.find('mxCell')
                    if mc is not None:
                        mc.set('value', o.get('label', '')); cells[o.get('id')] = mc
            lab = lambda c: html_to_text(c.get('value') or '').replace('\n', ' ').strip() if c is not None else '?'
            nodes = ['- ' + lab(c) for c in cells.values() if c.get('edge') != '1' and lab(c)]
            edges = [f"- {lab(cells.get(c.get('source'))) or '(no text)'} -> {lab(cells.get(c.get('target'))) or '(no text)'}"
                     + (f' ({lab(c)})' if lab(c) else '') for c in cells.values() if c.get('edge') == '1']
            out.append(f'### Diagram: {name}\n\n**Nodes**\n' + '\n'.join(nodes) + ('\n\n**Edges**\n' + '\n'.join(edges) if edges else ''))
        return '\n\n'.join(out)

    def xmind(self, b):
        z = zipfile.ZipFile(io.BytesIO(b)); out = []
        if 'content.json' in z.namelist():
            def walk(t, d):
                out.append('  ' * d + '- ' + (t.get('title') or ''))
                for ch in (t.get('children') or {}).get('attached', []):
                    walk(ch, d + 1)
            for sheet in json.loads(z.read('content.json')):
                out.append(f"### {sheet.get('title', '')}"); walk(sheet['rootTopic'], 0)
        else:
            for el in ET.fromstring(z.read('content.xml')).iter():
                if el.tag.endswith('title') and el.text:
                    out.append('- ' + el.text)
        return '\n'.join(out)

    def eml(self, b):
        m = email.message_from_bytes(b, policy=policy.default)
        body = m.get_body(preferencelist=('plain', 'html'))
        t = body.get_content() if body else ''
        if body is not None and body.get_content_type() == 'text/html':
            t = html_to_text(t)
        att = [p.get_filename() for p in m.iter_attachments() if p.get_filename()]
        return f"Subject: {m['subject']}\nDate: {m['date']}\n\n{t.strip()}" + ('\n\nAttachments: ' + ', '.join(att) if att else '')

    def process(self, rel, b):
        ext = os.path.splitext(rel)[1].lower()
        try:
            if ext in IMG_EXT:
                self.images.append((rel, '', b)); return
            if ext == '.zip':
                z = zipfile.ZipFile(io.BytesIO(b))
                members = [n for n in z.namelist() if not n.endswith('/')]
                self.texts.append((rel, '\n'.join('- ' + n for n in members), f'zip, {len(members)} files expanded'))
                for n in members:
                    self.process(rel + '/' + n, z.read(n))
                return
            if ext in ('.pem', '.crt', '.cer'):
                s = decode(b)
                if 'PRIVATE KEY' in s:
                    self.texts.append((rel, '(Private key. Content removed.)', 'private key, removed')); return
            t = None
            if ext == '.docx': t = self.docx(b, rel)
            elif ext == '.xlsx': t = self.xlsx(b)
            elif ext == '.pptx': t = self.pptx(b, rel)
            elif ext == '.pdf': t = self.pdf(b, rel)
            elif ext == '.drawio': t = self.drawio(b)
            elif ext == '.xmind': t = self.xmind(b)
            elif ext == '.eml': t = self.eml(b)
            elif ext in ('.html', '.htm'): t = html_to_text(self._pull_data_images(decode(b), rel))
            elif ext in CODE_EXT: t = f'```{CODE_EXT[ext]}\n{decode(b).rstrip()}\n```'
            elif looks_binary(b):
                self.texts.append((rel, f'(Binary {ext or "file"}; content not included.)', 'binary, skipped')); return
            else:
                t = self._pull_data_images(decode(b), rel)
            if t is None:
                self.texts.append((rel, '(Converter not installed; content not included. See build report.)', 'converter missing')); return
            self.texts.append((rel, t, 'text'))
        except Exception as e:
            self.texts.append((rel, f'(Conversion failed: {e}. Open the original.)', f'failed: {e}'))

# ---------------------------------------------------------------- scan

def cmd_scan(a):
    patterns = DEFAULT_EXCLUDES + (a.exclude or [])
    flagged, excluded, total = [], [], 0
    for root, ds, fs in os.walk(a.src):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(root, f); rel = os.path.relpath(p, a.src).replace('\\', '/'); total += 1
            if is_excluded(rel, patterns):
                excluded.append(rel); continue
            if os.path.getsize(p) > 20 * 1024 * 1024:
                continue
            with open(p, 'rb') as fh:
                b = fh.read()
            if looks_binary(b) and not rel.lower().endswith(('.pem', '.key')):
                continue
            lines = decode(b).splitlines()
            for kind, pat in SECRET_PATTERNS:
                hits = [i + 1 for i, line in enumerate(lines) if pat.search(line)]
                if hits:
                    flagged.append((rel, kind, hits[:5]))
    print(f'Scanned {total} files under {a.src}\n')
    print(f'Excluded by name ({len(excluded)}): these will NOT be read or packed')
    for r in excluded:
        print('  -', r)
    print(f'\nLooks like secrets ({len(flagged)}): values are not printed. Review each file yourself.')
    for r, kind, hits in flagged:
        print(f'  - {r}  [{kind}] lines {", ".join(map(str, hits))}')
    print('\nNext: remove or exclude (--exclude "pattern") anything that must not be shared, then run build.')

# ---------------------------------------------------------------- build

SKILL_TEMPLATE = '''---
name: {skill}
description: Answers questions about the projects {owner} worked on ({projects}), from a snapshot of their working documents taken {snapshot}. Use when someone asks what was decided and why, where a document is, what is still open, or how a feature was designed.
---

# {display}

Answer questions about {owner}'s projects from the bundled snapshot ({snapshot}) of {source}.

## Locating the files

Files ship in `references/` next to this SKILL.md. If a relative path does not resolve, search for `**/{skill}/references/index.md` before concluding anything is missing. If nothing is found, say the knowledge base is not reachable and do not answer from general knowledge.

## How to answer

1. Read `references/index.md`: what each project is, which work note to read first, core files, and which source wins when sources conflict.
2. Read the project's work note if there is one. It holds the latest decisions, open items and document locations.
3. For detail, grep `references/projects/<project>/` for the key terms of the question (both languages, ticket numbers, field names). Grep large files first, then read only the matching sections. Use `references/catalog/<project>.md` to find a file by its original name.
4. For screens, prototypes or diagrams, open the images listed under "Related images" at the end of a text file, or in `references/images/<project>/`.
5. Give the conclusion first, then the evidence. Cite each source by its original path (the `source:` line in the file header) so the reader can open the original.
6. Reply in the asker's language.

## Rules

- Answer only from these files. If they do not cover the question, say so and suggest where to look. Do not guess.
- This is a historical snapshot. Current system behaviour and current decisions live in the team's tracker, specs and code; say so when the answer depends on them.
- When sources conflict, show both and where each comes from. Among versions of one document, prefer the latest and say which one was used.
- Masked numbers stay masked; do not try to reconstruct them. Never output personal data, credentials or keys.
- When asked to draft tickets or documents, produce a draft only; the asker reviews and publishes it.
- Notes about {owner}'s personal working habits are preferences, not team rules.
'''

def core_candidates(items, k=12):
    key = re.compile(r'(?i)(readme|prd|spec|design|context|overview|summary|decision|faq|notes?|需求|设计|方案|总结|说明|笔记)')
    scored = sorted(items, key=lambda x: (0 if key.search(x[0]) else 1, x[0].count('/'), -x[2]))
    return scored[:k]

def cmd_build(a):
    src = os.path.abspath(a.src)
    name = a.name
    if not re.match(r'^[a-z0-9][a-z0-9-]*$', name):
        sys.exit('--name must be lowercase letters, digits and hyphens, e.g. alex-projects-knowledge')
    skill = a.skill or re.sub(r'-knowledge$', '', name)
    out = os.path.abspath(a.out or name)
    if os.path.exists(out):
        sys.exit(f'{out} already exists. Remove it or choose --out.')
    snapshot = a.snapshot or datetime.date.today().isoformat()
    label = a.source_label or os.path.basename(src)
    owner = a.owner or 'the previous owner'
    display = a.display_name or f"{owner}'s project knowledge base"
    patterns = DEFAULT_EXCLUDES + (a.exclude or [])
    proj_map = dict(m.split('=', 1) for m in (a.map or []))
    notes_dir = a.notes_dir

    conv = Converter(); skipped = []
    for root, ds, fs in os.walk(src):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(root, f); rel = os.path.relpath(p, src).replace('\\', '/')
            if is_excluded(rel, patterns):
                skipped.append(rel); continue
            with open(p, 'rb') as fh:
                conv.process(rel, fh.read())

    def project_of(rel):
        top = rel.split('/')[0] if '/' in rel else '_root'
        if top in proj_map:
            return proj_map[top]
        if notes_dir and top == notes_dir:
            return 'work-notes'
        return safe_seg(re.sub(r'\s+', '-', top.strip()).lower()) if top != '_root' else 'root'

    ref = os.path.join(out, 'skills', skill, 'references')
    os.makedirs(ref)
    img_map = collections.defaultdict(list)
    pil = None
    try:
        from PIL import Image as pil
    except ImportError:
        conv.missing.add('pillow')
    for rel, suffix, data in conv.images:
        proj = project_of(rel)
        inner = rel.split('/', 1)[1] if '/' in rel else rel
        base = safe_path(inner) + (('__' + suffix) if suffix else '')
        dest = os.path.join(ref, 'images', proj, base + '.jpg')
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        try:
            if pil is None:
                raise RuntimeError('pillow not installed')
            im = pil.open(io.BytesIO(data))
            if im.mode in ('RGBA', 'LA', 'P'):
                bg = pil.new('RGB', im.size, 'white'); im2 = im.convert('RGBA'); bg.paste(im2, mask=im2.split()[-1]); im = bg
            else:
                im = im.convert('RGB')
            im.thumbnail((1600, 1600)); im.save(dest, 'JPEG', quality=72, optimize=True)
        except Exception:
            ext = os.path.splitext(rel)[1].lower()
            if ext in ('.jpg', '.jpeg', '.png') and not suffix:
                dest = dest[:-4] + ext
                with open(dest, 'wb') as fh:
                    fh.write(data)
            else:
                continue
        img_map[rel].append(os.path.relpath(dest, ref).replace('\\', '/'))

    rows = collections.defaultdict(list)  # proj -> (orig, kbfile, chars, note, masked, redacted)
    totals = collections.Counter()
    for rel, t, note in conv.texts:
        proj = project_of(rel)
        inner = rel.split('/', 1)[1] if '/' in rel else rel
        dest = os.path.join(ref, 'projects', proj, safe_path(inner) + '.md')
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        t, masked = mask_numbers(t)
        t, redacted = redact_secrets(t)
        if rel in img_map:
            t += '\n\n## Related images\n\n' + '\n'.join(f'- `{x}`' for x in img_map[rel])
        with open(dest, 'w', encoding='utf-8') as fh:
            fh.write(f'---\nsource: "{label}/{rel}"\nsnapshot: {snapshot}\nmasked_numbers: {masked}\nredacted_secrets: {redacted}\n---\n\n# {os.path.basename(rel)}\n\n{t}\n')
        kb = os.path.relpath(dest, ref).replace('\\', '/')
        rows[proj].append((rel, kb, len(t), note, masked, redacted))
        totals['files'] += 1; totals['masked'] += masked; totals['redacted'] += redacted
    for rel, imgs in img_map.items():
        if not any(r[0] == rel for r in rows[project_of(rel)]):
            rows[project_of(rel)].append((rel, imgs[0], 0, 'image', 0, 0))

    os.makedirs(os.path.join(ref, 'catalog'))
    for proj, items in rows.items():
        lines = [f'# Catalog: {proj}\n', '| Original file | Knowledge-base file | Note |', '| --- | --- | --- |']
        lines += [f'| {o} | `{k}` | {n} |' for o, k, _, n, _, _ in sorted(items)]
        with open(os.path.join(ref, 'catalog', proj + '.md'), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(lines) + '\n')

    idx = [f'# Index: {display}\n', f'Snapshot {snapshot}. Originals: {label}.\n',
           '## Layout\n',
           '- `projects/<project>/...`: one text file per original. Names are ASCII-only so the plugin installs; find a file by its original name in `catalog/<project>.md`, or grep the `source:` header line.',
           '- `images/<project>/...`: screenshots, prototype images, embedded images and scanned PDF pages (JPG).',
           '- Bank, card and IBAN-like numbers keep only the last 3-4 digits. Secret-looking values are replaced by `[REDACTED]`.\n',
           '## Projects\n',
           '<!-- TODO for the author: give every project one line on what it is, the note to read first, and which source wins when sources conflict. Delete this comment when done. -->\n']
    order = sorted(rows, key=lambda p: (p != 'work-notes', p))
    for proj in order:
        items = [r for r in rows[proj] if r[3] != 'image']
        idx.append(f'### {proj} ({len(rows[proj])} files)\n')
        idx.append('TODO: one line on what this project is.\n')
        if proj != 'work-notes' and 'work-notes' in rows:
            idx.append('- Read first: TODO (the matching file under `projects/work-notes/`)')
        idx.append(f'- Full list: `catalog/{proj}.md`')
        idx.append('- Core files:')
        idx += [f'  - `{k}`  ({o})' for o, k, _, _, _, _ in core_candidates(items)]
        idx.append('')
    with open(os.path.join(ref, 'index.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(idx) + '\n')

    projects_txt = ', '.join(p for p in order if p not in ('root',))
    with open(os.path.join(out, 'skills', skill, 'SKILL.md'), 'w', encoding='utf-8') as fh:
        fh.write(SKILL_TEMPLATE.format(skill=skill, owner=owner, projects=projects_txt, snapshot=snapshot, display=display, source=label))
    os.makedirs(os.path.join(out, '.claude-plugin'))
    with open(os.path.join(out, '.claude-plugin', 'plugin.json'), 'w', encoding='utf-8') as fh:
        json.dump({'name': name, 'displayName': display, 'version': '0.1.0',
                   'description': f"Knowledge base of the projects {owner} worked on. Snapshot {snapshot}.",
                   'author': {'name': owner}, 'keywords': ['knowledge', 'handover']}, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out, 'README.md'), 'w', encoding='utf-8') as fh:
        fh.write(f'# {display}\n\nAsk Claude about {owner}\'s projects; it searches this snapshot ({snapshot}) and cites the original file.\n\n'
                 f'Install: upload `{name}.plugin` on the Plugins page in Claude, then ask a project question.\n\n'
                 'This is a snapshot. For current behaviour and decisions, the team\'s tracker, specs and code take precedence.\n')

    report = [f'Built {out}', f'  text files: {totals["files"]}', f'  images: {sum(len(v) for v in img_map.values())}',
              f'  numbers masked: {totals["masked"]}', f'  secret-looking values redacted: {totals["redacted"]}',
              f'  excluded by name: {len(skipped)}']
    fails = [(r, n) for p in rows.values() for r, _, _, n, _, _ in p if n.startswith(('failed', 'converter'))]
    if conv.missing:
        report.append(f'  missing converters: pip install {" ".join(sorted(conv.missing))}')
    if fails:
        report.append(f'  not converted ({len(fails)}):')
        report += [f'    - {r}: {n}' for r, n in fails[:30]]
    report.append(f'\nNext: fill the TODO lines in skills/{skill}/references/index.md, review SKILL.md, then run: build_kb.py pack "{out}"')
    print('\n'.join(report))

# ---------------------------------------------------------------- pack

def cmd_pack(a):
    root = os.path.abspath(a.plugin_dir)
    manifest = os.path.join(root, '.claude-plugin', 'plugin.json')
    if not os.path.exists(manifest):
        sys.exit('No .claude-plugin/plugin.json here. Point pack at the folder build created.')
    name = json.load(open(manifest, encoding='utf-8'))['name']
    files, bad, todo, secrets = [], [], [], []
    for r, ds, fs in os.walk(root):
        for f in fs:
            p = os.path.join(r, f); rel = os.path.relpath(p, root).replace('\\', '/')
            files.append((p, rel))
            if not all(OK_SEG.match(s) or s == '.claude-plugin' for s in rel.split('/')):
                bad.append(rel)
            if rel.endswith('.md'):
                t = open(p, encoding='utf-8').read()
                if 'TODO' in t and rel.endswith(('index.md', 'SKILL.md')):
                    todo.append(rel)
                for kind, pat in SECRET_PATTERNS:
                    if pat.search(t):
                        secrets.append((rel, kind))
    if bad:
        print('Non-ASCII or unsafe names (installers reject these):'); [print('  -', b) for b in bad[:20]]
        sys.exit(1)
    if secrets:
        print('Secret-looking text still present (values not shown):'); [print(f'  - {r} [{k}]') for r, k in secrets[:20]]
        if not a.force:
            sys.exit('Fix these, or re-run with --force if you have checked them.')
    if todo:
        print('Warning: TODO left in', ', '.join(todo))
    dest = os.path.abspath(a.out or os.path.join(os.path.dirname(root), name + '.plugin'))
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        for p, rel in sorted(files, key=lambda x: x[1]):
            z.write(p, rel)
    print(f'Packed {len(files)} files -> {dest} ({os.path.getsize(dest) / 1024 / 1024:.1f} MB)')
    print('Next: upload it on the Plugins page in Claude and ask it 5-10 real questions (see references/verification-questions.md).')

# ---------------------------------------------------------------- cli

def cmd_ai_inventory(a):
    """List the AI assets that need a handover decision. Prints names and counts, never file content."""
    home = os.path.expanduser(a.claude_dir or '~/.claude')
    out = collections.OrderedDict()
    def rel(p): return os.path.relpath(p, home).replace(os.sep, '/')
    if not os.path.isdir(home):
        print(f'No Claude Code folder at {home}. Use --claude-dir if it lives elsewhere.'); return
    g = os.path.join(home, 'CLAUDE.md')
    out['Global instructions (CLAUDE.md)'] = [rel(g)] if os.path.isfile(g) else []
    mem, sess = [], []
    pdir = os.path.join(home, 'projects')
    if os.path.isdir(pdir):
        for proj in sorted(os.listdir(pdir)):
            d = os.path.join(pdir, proj)
            if not os.path.isdir(d): continue
            md = os.path.join(d, 'memory')
            if os.path.isdir(md):
                n = len([f for f in os.listdir(md) if f.endswith('.md')])
                if n: mem.append(f'{proj}: {n} memory files')
            n = len([f for f in os.listdir(d) if f.endswith('.jsonl')])
            if n: sess.append(f'{proj}: {n} sessions')
    out['Memory (per project folder)'] = mem
    out['Conversations (per project folder)'] = sess
    for name, sub in (('Personal skills', 'skills'), ('Personal agents', 'agents'), ('Personal slash commands', 'commands')):
        d = os.path.join(home, sub)
        out[name] = sorted(x for x in os.listdir(d) if not x.startswith('.')) if os.path.isdir(d) else []
    plug = []
    inst = os.path.join(home, 'plugins', 'installed_plugins.json')
    if os.path.isfile(inst):
        try:
            data = json.load(open(inst, encoding='utf-8'))
            plug = sorted((data.get('plugins') or data).keys())
        except Exception:
            plug = ['(could not read installed_plugins.json)']
    out['Installed plugins'] = plug
    found = []
    for root in a.root or []:
        for dp, dns, fns in os.walk(os.path.expanduser(root)):
            dns[:] = [x for x in dns if x not in ('node_modules', '.git', '__pycache__', '.venv')]
            if 'CLAUDE.md' in fns: found.append(os.path.join(dp, 'CLAUDE.md'))
            if os.path.basename(dp) == '.claude' and os.path.isdir(os.path.join(dp, 'skills')):
                found.append(os.path.join(dp, 'skills') + os.sep)
    out['Project instruction files and skills (under --root)'] = found
    for k, v in out.items():
        print(f'\n## {k} ({len(v)})')
        for x in v: print('  - ' + x)
    print('\nNot visible from here: AI-made documents, artifacts, projects and shared links in the Claude apps. List them by hand.')
    print('Next: decide for each item - distill into work notes, move to a team repo, keep as personal, or delete on the last day.')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    i = sub.add_parser('ai-inventory'); i.add_argument('--claude-dir', help='default ~/.claude')
    i.add_argument('--root', action='append', help='also look for CLAUDE.md and .claude/skills under this folder')
    s = sub.add_parser('scan'); s.add_argument('src'); s.add_argument('--exclude', action='append')
    b = sub.add_parser('build'); b.add_argument('src'); b.add_argument('--name', required=True)
    b.add_argument('--owner'); b.add_argument('--display-name'); b.add_argument('--skill')
    b.add_argument('--snapshot'); b.add_argument('--source-label', help='where colleagues find the originals, e.g. "Shared drive: Team/Handover"')
    b.add_argument('--notes-dir', help='top-level folder that holds the AI work notes')
    b.add_argument('--map', action='append', help='rename a top-level folder: "原文件夹=ascii-name"')
    b.add_argument('--exclude', action='append', help='extra glob to skip, e.g. "*客户*"'); b.add_argument('--out')
    p = sub.add_parser('pack'); p.add_argument('plugin_dir'); p.add_argument('--out'); p.add_argument('--force', action='store_true')
    a = ap.parse_args()
    {'ai-inventory': cmd_ai_inventory, 'scan': cmd_scan, 'build': cmd_build, 'pack': cmd_pack}[a.cmd](a)

if __name__ == '__main__':
    main()
