""""Save to tags" on the BPM & Key page (v.8.10.0): the window that shows what will be written, and the saving itself."""
from __future__ import annotations

import dataclasses

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from core import safety
from core.errors import Cancelled
from core.flow import FlowRow
from core.widgets import Segmented, button, confirm, label

from . import logic, tagging, texts


class TagWindow(QDialog):
    """What "Save to tags" will write into ``songs`` (``tagging.look`` has read their tags), with the choices that change
    it. Accepted: ``plan`` and ``to_original`` say what to do."""

    def __init__(self, parent, songs: list[tagging.Song]):
        super().__init__(parent)
        self.songs = songs
        self.to_original = False
        self.setWindowTitle(texts.TAGS_TITLE)
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        self.summary = label('', 'section', wrap=True)
        layout.addWidget(self.summary)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(texts.TAGS_KEY_STYLE, 'dim'))
        self.style_box = Segmented(list(tagging.KEY_STYLES.items()), logic.options()['key_style'])
        self.style_box.setAccessibleName(texts.TAGS_KEY_STYLE)
        self.style_box.on_change(self._style_chosen)
        row.addWidget(self.style_box)
        row.addStretch()
        layout.addLayout(row)

        self.unsure = QCheckBox()
        self.unsure.setToolTip(texts.TAGS_UNSURE_TIP)
        self.replace = QCheckBox()
        self.replace.setToolTip(texts.TAGS_REPLACE_TIP)
        for box in (self.unsure, self.replace):
            box.toggled.connect(self._update)
            layout.addWidget(box)
        self.differs = QPlainTextEdit()                 # what is replaced, song by song
        self.differs.setReadOnly(True)
        self.differs.setAccessibleName(texts.TAGS_DIFFER_NAME)
        self.differs.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.differs.setTabChangesFocus(True)
        self.differs.setFixedHeight(110)
        layout.addWidget(self.differs)
        self.notes = label('', 'dim', wrap=True)
        layout.addWidget(self.notes)
        self.problems = label('', 'warning', wrap=True)
        layout.addWidget(self.problems)
        layout.addWidget(label(texts.TAGS_WHERE.format(folder=safety.TAGGED), 'dim', wrap=True))
        layout.addStretch()

        foot = FlowRow(spacing=6, align='right')
        foot.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.original_button = button(texts.TAGS_ORIGINAL, self._save_to_original, None, texts.TAGS_ORIGINAL_TIP, icon='edit')
        foot.addWidget(self.original_button)
        self.save_button = button('', self.accept, 'primary', icon='save')
        self.save_button.setDefault(True)
        foot.addWidget(self.save_button)
        layout.addLayout(foot)
        self._update()
        self.save_button.setFocus(Qt.FocusReason.OtherFocusReason)

    def _style_chosen(self, style: str):
        logic.save_options(key_style=style)
        self._update()

    def _update(self, *_):
        plan = self.plan = tagging.plan(self.songs, self.style_box.value(), unsure=self.unsure.isChecked(),
                                        replace_old=self.replace.isChecked())
        count = len(plan.changes)
        self.summary.setText(texts.TAGS_WRITES.format(count=count) if count else texts.TAGS_NOTHING)
        for box, words, number in ((self.unsure, texts.TAGS_UNSURE, plan.unsure),
                                   (self.replace, texts.TAGS_REPLACE, len(plan.differs))):
            box.setText(words.format(count=number))
            box.setVisible(bool(number) or box.isChecked())
        self.differs.setPlainText('\n'.join(plan.differs))
        self.differs.setVisible(bool(plan.differs))
        notes = [texts.TAGS_SAME.format(count=plan.same)] if plan.same else []
        if plan.rounded:
            notes.append(texts.TAGS_ROUNDED)
        self.notes.setText(' '.join(notes))
        self.notes.setVisible(bool(notes))
        if plan.problems:
            self.problems.setText(texts.TAGS_PROBLEMS.format(count=len(plan.problems), first=plan.problems[0]) + '.')
            self.problems.setToolTip('\n'.join(plan.problems[:40]))
        self.problems.setVisible(bool(plan.problems))
        self.save_button.setText(texts.TAGS_SAVE.format(count=count) if count else texts.SAVE_TAGS)
        self.save_button.setEnabled(bool(count))
        self.original_button.setEnabled(bool(count))

    def _save_to_original(self):
        # A song saved before stands for its copy in Tagged: that copy is written then, and the question says so.
        count, own = len(self.plan.changes), sum(song.own for song, _values in self.plan.changes)
        title, question = texts.TAGS_ORIGINAL_TITLE, texts.TAGS_ORIGINAL_CONFIRM.format(count=count - own)
        if own:
            note = texts.TAGS_OWN.format(count=own, folder=safety.TAGGED)
            question = f'{note}\n\n{question}'
            if own == count:
                title, question = texts.TAGS_OWN_TITLE, note + texts.TAGS_OWN_CONFIRM.format(count=own)
        if confirm(self, title, question):
            self.to_original = True
            self.accept()


class TagSaver:
    """The "Save to tags" button of ``page`` (the BPM & Key page): read the songs' tags, show the window, save."""

    def __init__(self, page):
        self.page = page

    def start(self, entries: list):
        page = self.page
        if page.busy() or not entries:
            return
        songs = [tagging.Song(entry.path, entry.result, page.shown_result(entry), entry.stamp) for entry in entries]
        guard = page.ctx.guard()

        def work(job):
            for number, song in enumerate(songs):
                job.token.check()
                if number % 10 == 0:
                    job.report(number / len(songs) * 100, texts.READING_OF.format(number=number + 1, total=len(songs)))
                tagging.look(song)
                song.own = guard.is_own(song.path)
            return songs

        page.run_job(texts.TAGS_JOB_LOOK, work, lambda found: self._ask(entries, found))
        page.status.setText(texts.TAGS_LOOKING)

    def _ask(self, entries: list, songs: list[tagging.Song] | None):
        page = self.page
        page.job_ended()
        if songs is None:
            page.status.setText(page.failure or texts.TAGS_NOT_SAVED)
            return
        window = TagWindow(page, songs)
        accepted = window.exec() == QDialog.DialogCode.Accepted
        window.deleteLater()
        if not accepted:
            page.status.setText(texts.TAGS_NOT_SAVED)
        elif page.busy():                           # songs were sent here while the window was open
            page.status.setText(texts.TAGS_NOT_SAVED + texts.TRY_LATER)
        else:
            entry_of = {id(song): entry for entry, song in zip(entries, songs)}
            self.save([(entry_of[id(song)], song, values) for song, values in window.plan.changes], window.to_original)

    def save(self, changes: list, to_original: bool):
        """``changes``: (entry of the list, its Song, what to write)."""
        page, guard = self.page, self.page.ctx.guard()
        outcomes: dict[int, object] = {}            # by place in the run; also read when it was cancelled

        def work(job):
            def ended(index, outcome, count):
                outcomes[index] = outcome
                job.report(count / len(changes) * 100, texts.TAGS_PROGRESS.format(
                    done=count, total=len(changes), name=changes[index][1].path.name))

            tagging.save_many([(song, values) for _entry, song, values in changes], guard, to_original=to_original,
                              cancel=job.token, log=job.log, on_result=ended)
            return True

        page.run_job(texts.TAGS_JOB_SAVE.format(count=len(changes)), work,
                     lambda finished: self._saved(changes, outcomes, finished, to_original))
        page.status.setText(texts.TAGS_SAVING.format(count=len(changes)))

    def _saved(self, changes: list, outcomes: dict, finished, to_original: bool):
        page = self.page
        page.job_ended()
        done, failed = [], 0
        for index, outcome in outcomes.items():
            entry, song, _values = changes[index]
            if isinstance(outcome, tagging.Done):
                saved = outcome.saved
                done.append(saved)
                entry.path, entry.stamp = saved.path, outcome.stamp     # a later save updates the copy, not one more
                entry.result = dataclasses.replace(entry.result, path=saved.path)
                entry.in_tags = tagging.InTags(saved.fields['bpm'], saved.fields['key'], song.now.kind)
                entry.saved = (texts.NOTE_SAVED_OWN if saved.own else texts.NOTE_SAVED_ORIGINAL if to_original
                               else texts.NOTE_UPDATED if saved.in_place else texts.NOTE_SAVED.format(folder=safety.TAGGED))
                entry.not_saved = ''
            elif not isinstance(outcome, Cancelled):
                failed += 1
                entry.saved, entry.not_saved = '', texts.NOTE_NOT_SAVED.format(reason=outcome)
        page.songs_saved([entry for entry, *_ in changes], done[-1].path if done else None)
        page.status.setText(self._result(len(changes), done, failed, finished, to_original))

    def _result(self, count: int, done: list, failed: int, finished, to_original: bool) -> str:
        said = '' if finished else (f'{self.page.failure} ' if self.page.failure else texts.TAGS_STOPPED)
        if to_original:
            in_bin = sum(saved.replaced.in_recycle_bin for saved in done)
            kept = len(done) - in_bin
            own = sum(saved.own for saved in done)
            words = texts.TAGS_SAVED_SONGS if own or len(done) < count else texts.TAGS_SAVED_ORIGINAL
            said += words.format(count=count, done=len(done))
            said += texts.TAGS_OWN_SAVED.format(count=own, folder=safety.TAGGED) if own else ''
            said += texts.TAGS_IN_BIN.format(count=in_bin) if in_bin else ''
            said += texts.TAGS_KEPT.format(count=kept, folder=safety.ORIGINALS) if kept else ''
        else:
            said += texts.TAGS_SAVED.format(count=count, done=len(done), folder=safety.TAGGED)
        return said + (texts.TAGS_FAILED.format(count=failed) if failed else '')
