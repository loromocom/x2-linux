#!/bin/sh
# Applied by build-x2-panel.sh inside the unpacked lxqt-panel-2.4.0 source.
#
# The list of windows that opens from a grouped task button closes itself
# 400 ms after the pointer leaves it. A context menu opened on one of its
# entries counts as leaving, so the list went away and took the menu with it:
# a window in a group could not be closed from its menu. Change: while such a
# menu is open, the list waits.
set -eu
f=plugin-taskbar/lxqtgrouppopup.cpp
grep -q '^void LXQtGroupPopup::closeTimerSlot()$' "$f"
awk '
    { print }
    /^#include <QDebug>$/ { print "#include <QApplication>"; print "#include <QMenu>" }
    /^void LXQtGroupPopup::closeTimerSlot\(\)$/ { slot = 1 }
    slot && /^\{$/ {
        slot = 0
        print "    // x2: a context menu of one of the entries is open: wait for it."
        print "    if (QMenu *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget()))"
        print "    {"
        print "        if (menu->parentWidget() && isAncestorOf(menu->parentWidget()))"
        print "        {"
        print "            mCloseTimer.start();"
        print "            return;"
        print "        }"
        print "    }"
    }' "$f" > "$f.new"
mv "$f.new" "$f"
grep -q 'x2: a context menu' "$f"
grep -q '^#include <QMenu>$' "$f"

# Build fix, not a change in behaviour: with Qt 6.12 this file no longer gets
# QFileInfo through another header.
f=plugin-quicklaunch/quicklaunchaction.cpp
grep -q '^#include "quicklaunchaction.h"$' "$f"
awk '{ print } /^#include "quicklaunchaction.h"$/ { print "#include <QFileInfo>" }' "$f" > "$f.new"
mv "$f.new" "$f"
grep -q '^#include <QFileInfo>$' "$f"

# Auto-hide by touch. A hidden panel comes back when the pointer enters its
# edge; a finger never "enters", and nothing outside could ask the panel to
# show itself. Change: the panel answers on the session bus as eco.x2.Panel,
# object /X2Panel: property Hidden, and method Reveal, which shows a hidden
# panel for 10 seconds and says whether it was hidden. x2-gestures uses
# both (bottom-edge swipe, long press).
h=panel/lxqtpanel.h
c=panel/lxqtpanel.cpp
[ "$(grep -c '^    Q_OBJECT$' "$h")" = 1 ]
[ "$(grep -c '^signals:$' "$h")" = 1 ]
[ "$(grep -c '^    readSettings();$' "$c")" = 1 ]
[ "$(grep -c '^#include <QPainter>$' "$c")" = 1 ]
awk '
    /^signals:$/ {
        print "public:"
        print "    // x2: see panel/edit.sh in the x2-linux repository"
        print "    bool x2Hidden() const { return mHidable && mHidden; }"
        print "public slots:"
        print "    Q_SCRIPTABLE bool Reveal();"
        print ""
    }
    { print }
    /^    Q_OBJECT$/ {
        print "    Q_CLASSINFO(\"D-Bus Interface\", \"eco.x2.Panel\")"
        print "    Q_PROPERTY(bool Hidden READ x2Hidden)"
    }' "$h" > "$h.new"
mv "$h.new" "$h"
awk '
    { print }
    /^#include <QPainter>$/ { print "#include <QDBusConnection>" }
    /^    readSettings\(\);$/ {
        print ""
        print "    // x2: let x2-gestures ask whether the panel is hidden and bring it up."
        print "    QDBusConnection::sessionBus().registerService(QStringLiteral(\"eco.x2.Panel\"));"
        print "    QDBusConnection::sessionBus().registerObject(QStringLiteral(\"/X2Panel\"), this,"
        print "        QDBusConnection::ExportScriptableSlots | QDBusConnection::ExportScriptableProperties);"
    }
    END {
        print ""
        print "// x2: show a hidden panel when asked from outside (a swipe by finger)."
        print "// A finger does not enter and leave the panel as a pointer does, so"
        print "// nothing would hide it again: ask for that after 10 seconds. An open"
        print "// menu of the panel keeps it shown, as always."
        print "bool LXQtPanel::Reveal()"
        print "{"
        print "    if (!mHidable || !mHidden)"
        print "        return false;"
        print "    showPanel(true);"
        print "    QTimer::singleShot(10000, this, &LXQtPanel::hidePanel);"
        print "    return true;"
        print "}"
    }' "$c" > "$c.new"
mv "$c.new" "$c"
grep -q 'eco.x2.Panel' "$h"
grep -q 'bool LXQtPanel::Reveal()' "$c"
grep -q '^#include <QDBusConnection>$' "$c"
grep -q 'registerObject(QStringLiteral("/X2Panel")' "$c"

# Start button by mode. With the keyboard cover attached the button opens the
# start menu, as always. In tablet mode (x2-switchd writes "mode=tablet" to
# /run/x2-switchd/state) the menu's search field gets no on-screen keyboard:
# the menu is a pop-up, and a touch on the keyboard closes it. So there the
# button runs x2-launcher instead, the search launcher that brings the
# keyboard with it. And the menu can be asked for from outside: object
# /X2Menu, method Toggle (interface eco.x2.Menu), which does what a press of
# the button does; labwc binds Ctrl+Esc to it.
h=plugin-fancymenu/lxqtfancymenu.h
c=plugin-fancymenu/lxqtfancymenu.cpp
[ "$(grep -c '^class LXQtFancyMenu : public QObject, public ILXQtPanelPlugin$' "$h")" = 1 ]
[ "$(grep -c '^protected slots:$' "$h")" = 1 ]
[ "$(grep -c '^#include <QMetaEnum>$' "$c")" = 1 ]
[ "$(grep -c '^void LXQtFancyMenu::showHideMenu()$' "$c")" = 1 ]
[ "$(grep -c '^    connect(&mButton, &QToolButton::clicked, this, &LXQtFancyMenu::showHideMenu);$' "$c")" = 1 ]
awk '
    /^protected slots:$/ {
        print "public slots:"
        print "    // x2: see panel/edit.sh in the x2-linux repository"
        print "    Q_SCRIPTABLE void Toggle() { showHideMenu(); }"
        print ""
    }
    { print }
    /^class LXQtFancyMenu : public QObject, public ILXQtPanelPlugin$/ { cls = 1 }
    cls && /^    Q_OBJECT$/ {
        cls = 0
        print "    Q_CLASSINFO(\"D-Bus Interface\", \"eco.x2.Menu\")"
    }' "$h" > "$h.new"
mv "$h.new" "$h"
awk '
    { print }
    /^#include <QMetaEnum>$/ {
        print "#include <QDBusConnection>"
        print "#include <QFile>"
        print "#include <QProcess>"
    }
    /^    connect\(&mButton, &QToolButton::clicked, this, &LXQtFancyMenu::showHideMenu\);$/ {
        print ""
        print "    // x2: let a key binding open the menu (Toggle)."
        print "    QDBusConnection::sessionBus().registerObject(QStringLiteral(\"/X2Menu\"), this,"
        print "        QDBusConnection::ExportScriptableSlots);"
    }
    /^void LXQtFancyMenu::showHideMenu\(\)$/ { fn = 1 }
    fn && /^\{$/ {
        fn = 0
        print "    // x2: in tablet mode the search launcher takes the menu'"'"'s place."
        print "    QFile x2State(QStringLiteral(\"/run/x2-switchd/state\"));"
        print "    if (x2State.open(QIODevice::ReadOnly)"
        print "        && x2State.readAll().split('"'"'\\n'"'"').contains(QByteArrayLiteral(\"mode=tablet\")))"
        print "    {"
        print "        if (mWindow && mWindow->isVisible())"
        print "            mWindow->hide();"
        print "        QProcess::startDetached(QStringLiteral(\"x2-launcher\"), QStringList());"
        print "        return;"
        print "    }"
    }' "$c" > "$c.new"
mv "$c.new" "$c"
grep -q 'eco.x2.Menu' "$h"
grep -q 'Q_SCRIPTABLE void Toggle()' "$h"
grep -q 'registerObject(QStringLiteral("/X2Menu")' "$c"
grep -q 'mode=tablet' "$c"
grep -q '^#include <QProcess>$' "$c"
