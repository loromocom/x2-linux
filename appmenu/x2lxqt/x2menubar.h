// Added by x2-linux (appmenu/): hands a window's menu bar to D-Bus.
// LGPL-2.1-or-later, like the rest of lxqt-qtplugin.
#ifndef X2MENUBAR_H
#define X2MENUBAR_H

#include <qpa/qplatformmenu.h>
#include <QPointer>
#include <QString>
#include <QWindow>

// Wraps the D-Bus menu bar of Qt's built-in "generic" theme (Qt does not
// export that class, so it cannot be created directly) and adds one object
// per menu bar, /X2AppMenu/<n> beside Qt's /MenuBar/<n>, that tells
// x2-appmenu the program's app-id and when this menu bar's window was last
// the active one.
class X2MenuBar : public QPlatformMenuBar {
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "eco.x2.AppMenu")
    Q_PROPERTY(qlonglong LastActive READ lastActive)
    Q_PROPERTY(QString AppId READ appId)
public:
    // nullptr when the program is not on Wayland, no menu registrar is on the
    // session bus, or Qt has no D-Bus menu bar here; the program then keeps
    // its menu row.
    static QPlatformMenuBar *create();

    explicit X2MenuBar(QPlatformMenuBar *inner);
    ~X2MenuBar() override;

    void insertMenu(QPlatformMenu *menu, QPlatformMenu *before) override;
    void removeMenu(QPlatformMenu *menu) override;
    void syncMenu(QPlatformMenu *menu) override;
    void handleReparent(QWindow *newParentWindow) override;
    QWindow *parentWindow() const override;
    QPlatformMenu *menuForTag(quintptr tag) const override;
    QPlatformMenu *createMenu() const override;

    qlonglong lastActive() const { return lastActive_; }
    // The app-id this program's windows carry on Wayland, so that x2-appmenu
    // can match them even when it differs from the executable's name.
    QString appId() const;

private:
    void noteActive();
    void dropInfo();

    QPlatformMenuBar *inner_;
    QPointer<QWindow> window_;
    QMetaObject::Connection activeConn_;
    QString infoPath_;
    qlonglong lastActive_ = 0;
};

#endif
