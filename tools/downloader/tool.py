from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(
    id='downloader',
    title='Download',
    order=10,
    widget='tools.downloader.ui:DownloaderTab',
    tour='tools.downloader.tour',
    description=texts.DESCRIPTION,        # in the language in use: tool.py is read after the language is chosen
)
