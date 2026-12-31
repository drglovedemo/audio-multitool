from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(
    id='converter',
    title='Convert',
    order=30,
    widget='tools.converter.ui:ConverterTab',
    tour='tools.converter.tour',
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
