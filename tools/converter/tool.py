from core.toolkit import ToolSpec

TOOL = ToolSpec(
    id='converter',
    title='Convert',
    order=30,
    widget='tools.converter.ui:ConverterTab',
    description='Convert audio (or the audio of a video) to MP3, AAC, FLAC, WAV, ALAC, Ogg, Opus, AIFF, WavPack '
                'or any format FFmpeg offers.',
)
