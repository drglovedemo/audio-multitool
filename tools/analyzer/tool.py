from core.toolkit import ToolSpec

TOOL = ToolSpec(
    id='analyzer',
    title='BPM & Key',
    order=40,
    widget='tools.analyzer.ui:AnalyzerTab',
    description='Finds the tempo (BPM) and musical key of songs, with Camelot codes for DJ mixing. Works offline.',
)
