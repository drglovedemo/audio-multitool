from core.toolkit import ToolSpec

TOOL = ToolSpec(
    id='downloader',
    title='Download',
    order=10,
    widget='tools.downloader.ui:DownloaderTab',
    description='Download audio (or video) from YouTube, SoundCloud, Bandcamp and 1,000+ other sites.',
)
