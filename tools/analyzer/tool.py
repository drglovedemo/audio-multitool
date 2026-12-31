from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(
    id='analyzer',
    title='BPM & Key',
    order=40,
    widget='tools.analyzer.ui:AnalyzerTab',
    tour='tools.analyzer.tour',
    tour_name=texts.TOUR_NAME,
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
