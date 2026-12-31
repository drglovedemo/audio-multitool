"""The guided tours (v.8.41.0): the real control is lit, the rest is dimmed, and a card beside it says what it is for.

``tours.py`` starts and ends them and puts the window back as it was, ``guide.py`` goes from step to step, ``veil.py`` dims and
keeps clicks away, ``card.py`` is the card, ``general.py`` the steps about the window itself. What a tool is for, the tool says
itself: ``tools/<name>/tour.py`` (``core/tour.py``). Nothing here knows a tool by name.

Without this folder the app works as before: ``MainWindow`` then offers no tours, and no button for one is made."""
