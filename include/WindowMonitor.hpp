#ifndef WINDOW_MONITOR_HPP
#define WINDOW_MONITOR_HPP

#include <string>
#include <X11/Xlib.h>

struct ActiveWindowInfo {
    std::string wmClass;
    std::string title;
};

class WindowMonitor {
public:
    WindowMonitor();
    ~WindowMonitor();

    bool isConnected() const;
    ActiveWindowInfo getActiveWindow();

private:
    Display* display_;
    Atom netActiveWindow_;
    Atom netWmName_;
    Atom utf8String_;

    static int x11ErrorHandler(Display* d, XErrorEvent* e);
};

#endif
