from core import media
from core.toolkit import Line, ToolSpec

from . import texts

TOOL = ToolSpec(
    id='converter',
    title='Convert',
    order=30,
    widget='tools.converter.ui:ConverterTab',
    tour='tools.converter.tour',
    explorer=(Line('converter', texts.EXPLORER, texts.EXPLORER_ALONE, lambda: media.MEDIA_EXTENSIONS),),
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
