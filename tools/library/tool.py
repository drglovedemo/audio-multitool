from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(
    id='library',
    title='Library & Tags',
    order=20,
    widget='tools.library.ui:LibraryTab',
    tour='tools.library.tour',
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
