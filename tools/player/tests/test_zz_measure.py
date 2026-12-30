from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

from .test_list_queue import *    # noqa: F401,F403


def test_measure(tab):    # noqa: F811
    t = tab.table
    for name, row in (('folder', t.topLevelItem(0)), ('song', item(tab, 'a')), ('x', item(tab, 'x'))):
        for column in range(4):
            i = t.indexFromItem(row, column)
            o = QStyleOptionViewItem()
            t.initViewItemOption(o)
            d = t.itemDelegateForIndex(i)
            h = d.sizeHint(o, i).height()
            d.initStyleOption(o, i)
            print('M', name, column, 'hint', h, 'deco', o.decorationSize.height(), 'text', o.fontMetrics.height(), 'row', t.visualItemRect(row).height(), 'bottom', t.visualItemRect(row).bottom())
    print('M drop y', t.viewport().height() - 40, 'table', t.height(), 'page scroll', tab.scroll.verticalScrollBar().maximum(), 'list bar', t.verticalScrollBar().maximum())
