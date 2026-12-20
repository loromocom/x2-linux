// Added by x2-linux (appmenu/). LGPL-2.1-or-later.
#include "x2menubar.h"

#include <qpa/qplatformintegration.h>
#include <qpa/qplatformtheme.h>
#include <private/qguiapplication_p.h>
#include <QDBusConnection>
#include <QDBusConnectionInterface>
#include <QCoreApplication>
#include <QDateTime>
#include <QFileInfo>
#include <QGuiApplication>
#include <QSet>

namespace {
// Highest /MenuBar/<n> seen so far. Qt numbers them with one counter per
// process, so a new one is never far above the last.
int highest = 0;

QSet<int> menuBarNumbers()
{
    QSet<int> found;
    const QDBusConnection bus = QDBusConnection::sessionBus();
    for (int n = 1; n <= highest + 32; ++n) {
        if (bus.objectRegisteredAt(QStringLiteral("/MenuBar/%1").arg(n)))
            found.insert(n);
    }
    return found;
}
}

QPlatformMenuBar *X2MenuBar::create()
{
    // Wayland only. On X11 Qt's menu bar calls the registrar and waits for an
    // answer, and the name holder (x2-appmenu-name.service) never answers.
    if (!QGuiApplication::platformName().startsWith(QLatin1String("wayland")))
        return nullptr;
    static const bool registrar = [] {
        const QDBusConnection bus = QDBusConnection::sessionBus();
        return bus.interface()
            && bus.interface()->isServiceRegistered(QStringLiteral("com.canonical.AppMenu.Registrar"));
    }();
    if (!registrar)
        return nullptr;
    static QPlatformTheme *generic = [] () -> QPlatformTheme * {
        QPlatformIntegration *pi = QGuiApplicationPrivate::platformIntegration();
        return pi ? pi->createPlatformTheme(QStringLiteral("generic")) : nullptr;
    }();
    if (!generic)
        return nullptr;
    QPlatformMenuBar *inner = generic->createPlatformMenuBar();
    return inner ? new X2MenuBar(inner) : nullptr;
}

X2MenuBar::X2MenuBar(QPlatformMenuBar *inner) : inner_(inner) {}

X2MenuBar::~X2MenuBar()
{
    dropInfo();
    delete inner_;
}

void X2MenuBar::insertMenu(QPlatformMenu *menu, QPlatformMenu *before) { inner_->insertMenu(menu, before); }
void X2MenuBar::removeMenu(QPlatformMenu *menu) { inner_->removeMenu(menu); }
void X2MenuBar::syncMenu(QPlatformMenu *menu) { inner_->syncMenu(menu); }
QWindow *X2MenuBar::parentWindow() const { return inner_->parentWindow(); }
QPlatformMenu *X2MenuBar::menuForTag(quintptr tag) const { return inner_->menuForTag(tag); }
QPlatformMenu *X2MenuBar::createMenu() const { return inner_->createMenu(); }

void X2MenuBar::handleReparent(QWindow *newParentWindow)
{
    const QSet<int> before = menuBarNumbers();
    inner_->handleReparent(newParentWindow);
    const QSet<int> after = menuBarNumbers();

    // The number Qt just gave this menu bar, if it registered one.
    int mine = 0;
    for (int n : after) {
        highest = qMax(highest, n);
        if (!before.contains(n))
            mine = qMax(mine, n);
    }
    const int old = infoPath_.isEmpty() ? 0 : infoPath_.section(QLatin1Char('/'), -1).toInt();
    if (mine) {
        dropInfo();
        infoPath_ = QStringLiteral("/X2AppMenu/%1").arg(mine);
        QDBusConnection::sessionBus().registerObject(infoPath_, this, QDBusConnection::ExportAllProperties);
    } else if (old && !after.contains(old)) {
        dropInfo();   // Qt took the menu bar off the bus
    }

    if (window_ != newParentWindow) {
        QObject::disconnect(activeConn_);
        window_ = newParentWindow;
        if (window_)
            activeConn_ = connect(window_, &QWindow::activeChanged, this, &X2MenuBar::noteActive);
    }
    noteActive();
}

QString X2MenuBar::appId() const
{
    const QString desktop = QGuiApplication::desktopFileName();
    return desktop.isEmpty() ? QFileInfo(QCoreApplication::applicationFilePath()).fileName() : desktop;
}

void X2MenuBar::noteActive()
{
    if (window_ && window_->isActive())
        lastActive_ = QDateTime::currentMSecsSinceEpoch();
}

void X2MenuBar::dropInfo()
{
    if (!infoPath_.isEmpty())
        QDBusConnection::sessionBus().unregisterObject(infoPath_);
    infoPath_.clear();
}
