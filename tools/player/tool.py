from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(
    id='player',
    title='Player',
    order=50,
    widget='tools.player.ui:PlayerTab',
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
