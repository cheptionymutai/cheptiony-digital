#!/usr/bin/env python3
"""
update_site.py  -  cheptiony.com clean-up

What it does (edits your files in place, nothing is retyped):
  1. Removes the "Renewed Mind Guide" and "From Freelance to Fortune" links from the header
     (desktop Ventures menu + mobile menu) and the footer, on any page.
  2. Homepage: deletes the Renewed Mind banner section and the Book teaser section.
  3. Homepage: turns the floating "Watch on YouTube" badge into a button row with a second button,
     "YouTube Partnerships", that links to /ratecard.
  4. Journey page: trims the bio sentence that mentions the book and the Renewed Mind community.
  5. Reports any other mention it could not safely remove, so you can fix those by hand.

Safety: it only writes a file if the page's tags still balance afterwards, and it can be run twice.

Usage:
    python3 update_site.py --dry-run public/index.html public/journey.html     # preview only
    python3 update_site.py public/*.html                                       # apply
"""
import re
import sys
from pathlib import Path

BOOK_HREF = r'/(?:renewed-mind|book)\.html'
LINE_PATTERNS = [
    re.compile(r'^[ \t]*<a href="' + BOOK_HREF + r'"[^\n]*</a>[ \t]*\n', re.M),            # header menus
    re.compile(r'^[ \t]*<li><a href="' + BOOK_HREF + r'"[^\n]*</a></li>[ \t]*\n', re.M),   # footer list
]
LEFTOVER = re.compile(r'renewed[ -]mind|freelance[ -]to[ -]fortune|href="/book|href="/renewed', re.I)
BALANCE_TAGS = ['div', 'section', 'a', 'nav', 'footer', 'ul', 'li', 'p', 'span', 'button', 'form', 'h1', 'h2', 'h3', 'h4']


def balance_problems(text):
    return [t for t in BALANCE_TAGS if len(re.findall(r'<%s[\s>]' % t, text)) != text.count('</%s>' % t)]


def remove_section(text, marker):
    """Delete the <section> that follows the comment containing `marker` (comment included)."""
    cm = re.search(r'^[ \t]*<!--[^\n]*' + re.escape(marker), text, re.M)
    if not cm:
        return text, False
    start = cm.start()
    sec_open = text.find('<section', start)
    sec_close = text.find('</section>', sec_open)
    if sec_open == -1 or sec_close == -1:
        raise ValueError('could not find the section after the "%s" comment' % marker)
    if text.find('-->', start) > sec_open:
        raise ValueError('comment for "%s" does not close before the section starts' % marker)
    if text.find('<section', sec_open + 1, sec_close) != -1:
        raise ValueError('"%s" section contains another section; not touching it' % marker)
    end = sec_close + len('</section>')
    while end < len(text) and text[end] in '\r\n':
        end += 1
    return text[:start] + text[end:], True


BUTTON_ROW = '''</div>

        <!-- YouTube buttons -->
        <div class="mt-8 flex flex-wrap items-center justify-center md:justify-end gap-3">
          <a href="https://www.youtube.com/@cheptionymutai" target="_blank" rel="noopener"
             class="bg-red-600 hover:bg-red-500 transition text-white text-xs font-bold px-4 py-2.5 rounded-xl flex items-center gap-2 shadow-xl">{inner}</a>
          <a href="/ratecard"
             class="text-xs font-bold px-4 py-2.5 rounded-xl transition flex items-center gap-2 hover:bg-[#152036]"
             style="background:#0c1628;border:1px solid rgba(34,211,238,0.35);color:#22d3ee">
            YouTube Partnerships &rarr;
          </a>
        </div>'''


def upgrade_youtube_badge(text):
    if 'YouTube Partnerships' in text:
        return text, False
    bm = re.search(r'<!-- YouTube badge -->\s*<a href="https://www\.youtube\.com/@cheptionymutai"[^>]*>(.*?)</a>', text, re.S)
    if not bm:
        return text, False
    closer = re.match(r'\s*</div>', text[bm.end():])
    if not closer:
        raise ValueError('unexpected markup after the YouTube badge')
    new_block = BUTTON_ROW.replace('{inner}', bm.group(1))
    text = text[:bm.start()] + new_block + text[bm.end() + closer.end():]
    text, n = re.subn(r'(<!-- Right: Slideshow -->\s*)<div class="flex justify-center md:justify-end">',
                      r'\1<div class="flex flex-col items-center md:items-end">', text)
    if n != 1:
        raise ValueError('could not find the slideshow column to re-align')
    return text, True


JOURNEY_OLD = re.compile(r'Writing <em>From Freelance to Fortune</em>\.\s*Building Reflection Friday and the Renewed Mind community\.')


def process(path, dry_run):
    original = path.read_text(encoding='utf-8')
    text = original
    report = []

    n_lines = 0
    for pat in LINE_PATTERNS:
        text, n = pat.subn('', text)
        n_lines += n
    if n_lines:
        report.append('removed %d menu/footer link line(s)' % n_lines)

    for marker, label in [('RENEWED MIND BANNER', 'Renewed Mind banner section'), ('BOOK TEASER', 'book teaser section')]:
        text, done = remove_section(text, marker)
        if done:
            report.append('removed the ' + label)

    text, done = upgrade_youtube_badge(text)
    if done:
        report.append('added the "YouTube Partnerships" button next to "Watch on YouTube"')

    text, n = JOURNEY_OLD.subn('Building Reflection Friday.', text)
    if n:
        report.append('trimmed the bio sentence about the book and Renewed Mind community')

    before, after = balance_problems(original), balance_problems(text)
    if after and set(after) - set(before):
        return report, ['ABORTED: tags would no longer balance (%s). File left untouched.' % ', '.join(after)], False

    leftovers = [(i + 1, l.strip()[:110]) for i, l in enumerate(text.splitlines()) if LEFTOVER.search(l)]
    if text != original and not dry_run:
        path.write_text(text, encoding='utf-8')
    return report, leftovers, text != original


def main(argv):
    dry = '--dry-run' in argv
    files = [Path(a) for a in argv if not a.startswith('--')]
    if not files:
        print(__doc__)
        return 1
    for f in files:
        if not f.exists():
            print('%s: not found' % f)
            continue
        try:
            report, leftovers, changed = process(f, dry)
        except ValueError as e:
            print('%s  [NOT CHANGED]\n   ! could not edit safely: %s. File left untouched; edit that part by hand.' % (f, e))
            continue
        print('%s  [%s]' % (f, 'would change' if (changed and dry) else 'changed' if changed else 'nothing to do'))
        for r in report:
            print('   - ' + r)
        for item in leftovers:
            if isinstance(item, str):
                print('   ! ' + item)
            else:
                print('   ! still mentions it, line %d: %s' % item)
    if dry:
        print('\n(dry run: no files were written)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
