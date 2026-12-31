from core.toolkit import Line, ToolSpec

from . import texts


def _files():
    from core import tags                   # only when the menu is written: it takes a moment to load
    return tags.SUPPORTED_EXTENSIONS


TOOL = ToolSpec(
    id='library',
    title='Library & Tags',
    order=20,
    widget='tools.library.ui:LibraryTab',
    tour='tools.library.tour',
    explorer=(Line('library', texts.EXPLORER, texts.EXPLORER_ALONE, _files),),
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
