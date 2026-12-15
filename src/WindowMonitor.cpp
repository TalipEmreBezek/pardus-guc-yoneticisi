#include "WindowMonitor.hpp"
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <algorithm>
#include <cctype>

int WindowMonitor::x11ErrorHandler(Display*, XErrorEvent*) {
    // Pencere sorgu sırasında kapanırsa (BadWindow) daemon'ın çökmesini engeller
    return 0;
}

WindowMonitor::WindowMonitor() : display_(nullptr) {
    XSetErrorHandler(WindowMonitor::x11ErrorHandler);
    display_ = XOpenDisplay(nullptr);
    if (display_) {
        netActiveWindow_ = XInternAtom(display_, "_NET_ACTIVE_WINDOW", True);
        netWmName_       = XInternAtom(display_, "_NET_WM_NAME", True);
        utf8String_      = XInternAtom(display_, "UTF8_STRING", True);
    }
}

WindowMonitor::~WindowMonitor() {
    if (display_) {
        XCloseDisplay(display_);
    }
}

bool WindowMonitor::isConnected() const {
    return display_ != nullptr;
}

ActiveWindowInfo WindowMonitor::getActiveWindow() {
    ActiveWindowInfo info{"desktop", "Masaustu"};
    if (!display_) return info;

    Window root = DefaultRootWindow(display_);
    Atom actualType;
    int actualFormat;
    unsigned long nItems, bytesAfter;
    unsigned char* prop = nullptr;

    Window activeWin = None;
    if (netActiveWindow_ != None &&
        XGetWindowProperty(display_, root, netActiveWindow_, 0, 1, False,
                           XA_WINDOW, &actualType, &actualFormat,
                           &nItems, &bytesAfter, &prop) == Success && prop) {
        if (nItems > 0) {
            activeWin = *reinterpret_cast<Window*>(prop);
        }
        XFree(prop);
    }

    if (activeWin == None) {
        int revertTo;
        XGetInputFocus(display_, &activeWin, &revertTo);
    }

    if (activeWin == None || activeWin == PointerRoot || activeWin == root) {
        return info;
    }

    // 1. WM_CLASS oku
    XClassHint classHint;
    if (XGetClassHint(display_, activeWin, &classHint)) {
        if (classHint.res_class && classHint.res_class[0] != '\0') {
            info.wmClass = classHint.res_class;
        } else if (classHint.res_name && classHint.res_name[0] != '\0') {
            info.wmClass = classHint.res_name;
        }
        if (classHint.res_name)  XFree(classHint.res_name);
        if (classHint.res_class) XFree(classHint.res_class);
    }

    // Küçük harfe çevir (eşleştirme tutarlılığı için)
    std::transform(info.wmClass.begin(), info.wmClass.end(), info.wmClass.begin(),
                   [](unsigned char c) { return std::tolower(c); });

    // 2. Pencere başlığını (_NET_WM_NAME) oku
    unsigned char* titleProp = nullptr;
    if (netWmName_ != None &&
        XGetWindowProperty(display_, activeWin, netWmName_, 0, 128, False,
                           utf8String_, &actualType, &actualFormat,
                           &nItems, &bytesAfter, &titleProp) == Success && titleProp) {
        if (nItems > 0) {
            info.title = reinterpret_cast<char*>(titleProp);
        }
        XFree(titleProp);
    }

    return info;
}
