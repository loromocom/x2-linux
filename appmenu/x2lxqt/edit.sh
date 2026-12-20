#!/bin/sh
# Applied by build-x2lxqt.sh inside the unpacked lxqt-qtplugin-2.4.0 source.
# Turns it into the "x2lxqt" theme: LXQt's theme plus the D-Bus menu bar.
set -eu
here=$(dirname "$0")
cp "$here/x2menubar.h" "$here/x2menubar.cpp" src/
# 1. own plugin key and file name, so the packaged libqtlxqt.so is untouched
sed -i 's/"Keys": \[ "lxqt" \]/"Keys": [ "x2lxqt" ]/' src/lxqtplatformtheme.json
sed -i 's/QLatin1String("lxqt")/QLatin1String("x2lxqt")/' src/main.cpp
sed -i 's/add_library(qtlxqt MODULE/add_library(qtx2lxqt MODULE/; s/target_compile_definitions(qtlxqt/target_compile_definitions(qtx2lxqt/; s/target_link_libraries(qtlxqt/target_link_libraries(qtx2lxqt/; s/install(TARGETS qtlxqt/install(TARGETS qtx2lxqt/' src/CMakeLists.txt
sed -i 's|^    lxqtsystemtrayicon.h$|    lxqtsystemtrayicon.h\n    x2menubar.h|; s|^    lxqtsystemtrayicon.cpp$|    lxqtsystemtrayicon.cpp\n    x2menubar.cpp|' src/CMakeLists.txt
# 2. the menu bar hand-over
sed -i 's|^    // virtual QPlatformMenuBar\* createPlatformMenuBar() const;$|    QPlatformMenuBar *createPlatformMenuBar() const override;|' src/lxqtplatformtheme.h
cat >> src/lxqtplatformtheme.cpp <<'EOT'

#include "x2menubar.h"

QPlatformMenuBar *LXQtPlatformTheme::createPlatformMenuBar() const
{
    return X2MenuBar::create();
}
EOT
grep -q 'x2lxqt' src/lxqtplatformtheme.json
grep -q 'x2lxqt' src/main.cpp
grep -q 'createPlatformMenuBar() const override' src/lxqtplatformtheme.h
grep -q 'x2menubar.cpp' src/CMakeLists.txt
grep -q 'add_library(qtx2lxqt' src/CMakeLists.txt
