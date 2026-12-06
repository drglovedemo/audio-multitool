from core.toolkit import ToolSpec

TOOL = ToolSpec(
    id='player',
    title='Player',
    order=50,
    widget='tools.player.ui:PlayerTab',
    description='Plays songs and videos (sound only) from a list. Never changes your files.',
)
