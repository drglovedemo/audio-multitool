from core import media
from core.toolkit import Line, ToolSpec

from . import texts

TOOL = ToolSpec(
    id='player',
    title='Player',
    order=5,
    widget='tools.player.ui:PlayerTab',
    tour='tools.player.tour',
    # videos are left alone: there it would only play the sound
    explorer=(Line('queue', texts.EXPLORER_QUEUE, texts.EXPLORER_QUEUE_ALONE, lambda: media.AUDIO_EXTENSIONS),
              Line('play', texts.EXPLORER_PLAY, texts.EXPLORER_PLAY_ALONE, lambda: media.AUDIO_EXTENSIONS)),
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
