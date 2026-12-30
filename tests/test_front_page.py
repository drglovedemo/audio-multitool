"""README.md and the two pages split from it (docs/guide.md, docs/from-source.md): pictures and links that exist."""
import re
from pathlib import Path

import pytest

from design import preview

ROOT = Path(__file__).resolve().parent.parent


def anchors(text: str) -> set[str]:
    """What GitHub calls each heading in a link."""
    return {re.sub(r'[^\w\- ]', '', line.lstrip('#').strip().lower()).replace(' ', '-') for line in text.splitlines()
            if re.match(r'#{1,6} ', line)}


def test_the_front_page_shows_every_picture_and_only_those_that_exist():
    shown = re.findall(r'!\[([^\]]*)\]\(docs/screenshots/([\w-]+\.png)\)', (ROOT / 'README.md').read_text(encoding='utf-8'))
    there = sorted(path.name for path in preview.FOLDER.iterdir() if not path.name.startswith('.'))
    assert sorted(name for _, name in shown) == there == sorted(f'{name}.png' for name in preview.PICTURES)
    assert all(words.strip() for words, _ in shown), 'a picture without a description'
    assert sum(path.stat().st_size for path in preview.FOLDER.glob('*.png')) < 1_500_000


@pytest.mark.parametrize('page', ('README.md', 'docs/guide.md', 'docs/from-source.md'))
def test_links_inside_the_project_lead_somewhere(page):
    text = (ROOT / page).read_text(encoding='utf-8')
    for target in re.findall(r'\]\(([^)\s]+)\)', text):
        if target.startswith('http'):
            continue
        name, _, heading = target.partition('#')
        to = (ROOT / page).parent / name if name else ROOT / page
        assert to.exists(), f'{page} → {target}'
        if heading:
            assert heading in anchors(to.read_text(encoding='utf-8')), f'{page} → {target}'
