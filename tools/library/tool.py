from core.toolkit import ToolSpec

TOOL = ToolSpec(
    id='library',
    title='Library & Tags',
    order=20,
    widget='tools.library.ui:LibraryTab',
    description='Edit tags and cover art (saved as copies), number and reorder tracks, '
                'and export for Apple Music or Spotify.',
)
