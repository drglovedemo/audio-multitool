from core import media
from core.toolkit import Line, ToolSpec, Under

from . import texts

TOOL = ToolSpec(
    id='analyzer',
    title='BPM & Key',
    order=40,
    widget='tools.analyzer.ui:AnalyzerTab',
    tour='tools.analyzer.tour',
    tour_name=texts.TOUR_NAME,
    explorer=(Line('analyzer', texts.EXPLORER, texts.EXPLORER_ALONE, lambda: media.MEDIA_EXTENSIONS),),
    under=(Under('dj_sets', texts.SETS_TITLE, 'list_music', texts.SETS_TIP),),
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
