from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(
    id='player',
    title='Player',
    order=5,
    widget='tools.player.ui:PlayerTab',
    tour='tools.player.tour',
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
