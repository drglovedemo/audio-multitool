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


def test_the_front_page_shows_one_skin_and_says_which():
    text = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert {look for _scene, look, _mode in preview.PICTURES.values()} == {'mono'} and '**Monochrome** skin' in text and '(docs/skins.md)' in text


def test_every_skin_is_shown_on_every_page():
    from core import skins, texts
    text = (ROOT / 'docs' / 'skins.md').read_text(encoding='utf-8')
    wanted = [f'{skin}-{page}.webp' for skin in preview.LOOKS for page in preview.PAGES]
    assert set(preview.LOOKS) == set(skins.NAMES) and len(wanted) == 56
    assert re.findall(r'!\[[^\]]+\]\(skins/([\w-]+\.webp)\)', text) == wanted
    assert sorted(path.name for path in preview.SKINS.iterdir() if not path.name.startswith('.')) == sorted(wanted)
    assert all(f'## {texts.SKIN_NAMES[skin]}' in text for skin in preview.LOOKS)
    assert sum(path.stat().st_size for path in preview.SKINS.glob('*.webp')) < 6_000_000


@pytest.mark.parametrize('page', ('README.md', 'docs/guide.md', 'docs/from-source.md', 'docs/skins.md'))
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
