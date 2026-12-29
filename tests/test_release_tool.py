"""packager/release.py: when it refuses, and what the release notes hold. (Nothing here asks GitHub.)"""
from packager import release

LOG = """# Changelog

## v.9.1.0 — 2 January 2030
- New.

## v.9.0.1 — 1 January 2030
- Never published.

## v.9.0.0 — 31 December 2029
- Published.

---
Older.
"""


def test_a_tag_on_the_target_is_no_reason_to_refuse():
    assert release.refusal('9.1.0', '', 'abc1234', {'9.0.0'}) == ''
    assert release.refusal('9.1.0', 'abc1234', 'abc1234', {'9.0.0'}) == ''
    assert 'not on the target' in release.refusal('9.1.0', 'def5678', 'abc1234', {'9.0.0'})
    assert 'already released' in release.refusal('9.1.0', 'abc1234', 'abc1234', {'9.1.0'})


def test_the_notes_end_at_the_last_published_version():
    notes = release.notes('9.1.0', {'9.0.0'}, LOG)
    assert notes.startswith('- New.') and 'v.9.0.1' in notes and 'Never published.' in notes
    assert 'v.9.0.0' not in notes and '- Published.' not in notes
    assert release.notes('9.1.0', {'9.0.1'}, LOG) == '- New.\n'
    assert 'Older' not in release.notes('9.1.0', set(), LOG)
