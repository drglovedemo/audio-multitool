"""What the documents say about the project is still so, as far as a program can tell."""
import re
import subprocess
from pathlib import Path

import pytest

from tests.test_front_page import anchors

ROOT = Path(__file__).resolve().parent.parent
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
PAGES = sorted(path.relative_to(ROOT).as_posix() for path in [*ROOT.glob('*.md'), *(ROOT / 'docs').glob('*.md'), *(ROOT / '.github').glob('*.md')]
               if path.name not in ('CHANGELOG.md', 'CLAUDE.md'))
# Endings, not files (`*_ui.py`).
ELSEWHERE = {'_ui.py'}


def files() -> list[str]:
    return subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                          creationflags=NO_WINDOW, check=True).stdout.split('\n')


@pytest.mark.parametrize('page', PAGES)
def test_every_link_inside_the_project_leads_somewhere(page):
    text = re.sub(r'```.*?```', '', (ROOT / page).read_text('utf-8'), flags=re.DOTALL)
    for target in re.findall(r'\]\(([^)\s]+)\)', text):
        if re.match(r'https?:|mailto:', target):
            own = re.match(r'https://github\.com/drglovedemo/audio-multitool/blob/main/([^#]+)#?(.*)', target)
            if own is None:
                continue
            to, heading = ROOT / own[1], own[2]
        else:
            name, _, heading = target.partition('#')
            to = (ROOT / page).parent / name if name else ROOT / page
        assert to.exists(), f'{page} → {target}'
        if heading:
            assert heading in anchors(to.read_text('utf-8')), f'{page} → {target}'


def test_the_layout_names_every_file_of_the_code():
    """A new file gets its line in docs/layout.md in the same commit (texts, tests and __init__.py are said once for all)."""
    text = (ROOT / 'docs' / 'layout.md').read_text('utf-8')
    code = [name for name in files() if name.endswith('.py') and name.split('/')[0] in ('app', 'core', 'tools', 'packager', 'design', 'perf') and (ROOT / name).exists()]
    missing = [name for name in code if '/tests/' not in name and not re.search(r'(__init__|__main__|texts|texts_es_mx|sitecustomize)\.py$', name)
               and not re.search(r'\b' + re.escape(Path(name).name) + r'\b|\b' + re.escape(Path(name).stem) + r'\b(?=[,;)/ ])', text)]
    assert not missing, 'docs/layout.md does not name: ' + ', '.join(missing)


@pytest.mark.parametrize('page', PAGES)
def test_every_python_file_a_document_names_is_there(page):
    there = {Path(name).name for name in files()}
    named = {Path(name).name for words in re.findall(r'`([^`\n]+)`', (ROOT / page).read_text('utf-8')) for name in re.findall(r'[\w./-]+\.pyw?\b', words)}
    assert not named - there - ELSEWHERE, page


@pytest.mark.parametrize('page', PAGES)
def test_no_document_says_what_goes_stale(page):
    text = (ROOT / page).read_text('utf-8')
    assert not re.search(r'^Last updated', text, re.MULTILINE | re.IGNORECASE)
    assert not re.search(r"GitHub(?: also)? (?:runs|tests|builds|starts)\b|\b(?:tested|built|started) (?:on|by) GitHub\b", text), f'{page}: nothing runs on GitHub'
    assert 'TODO lead' not in text
