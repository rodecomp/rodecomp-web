#include "UI/Window/UIWindowMgr.h"
#include "UI/Layout/SnapRectangle.h"
#include "UI/Party/MiniPartyWndAreaMgr.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceEnums.h"
#include <cassert>
#include <memory>

int main() {
    SnapRectangle fixed,dragged;
    int dx,dy;
    fixed.Set(100,50,80,40);
    dragged.Set(190,55,50,40);
    fixed.Snap(dragged,dx,dy);
    assert(dx==-10 && dy==-5);
    dragged.Set(191,55,50,40);
    fixed.Snap(dragged,dx,dy);
    assert(dx==0 && dy==0);
    fixed.ReverseEdges();
    assert(fixed.left.position==180 && fixed.top.position==90);
    fixed.ReverseEdges();
    assert(fixed.left.position==100 && fixed.top.position==50);
    assert(g_windowMgr.loginGridY == -25);
    g_windowMgr.dragAllItems=1;
    auto settings=g_windowMgr.SaveReplaySettings();
    assert(settings.size()==22);
    g_windowMgr.dragAllItems=0;
    for (size_t i=0;i<settings.size();++i) {
        assert(g_windowMgr.LoadReplaySettings({settings.begin(),settings.begin()+i})==-1);
        assert(g_windowMgr.dragAllItems==0);
    }
    auto bad=settings;
    bad[8]=255;
    assert(g_windowMgr.LoadReplaySettings(bad)==-1 && !g_windowMgr.dragAllItems);
    assert(g_windowMgr.LoadReplaySettings(settings)==22 && g_windowMgr.dragAllItems==1);
    const auto reserved=g_windowMgr.SaveReplayReserved();
    assert(g_windowMgr.LoadReplayReserved(reserved)==12);
    assert(!g_windowMgr.compactCompositionLayout);
    assert(g_windowMgr.policy[10011].actions[5] == 1);
    assert(g_windowMgr.policy[10011].actions[7] == 1);

    const auto language = g_language;
    const auto service = g_serviceType;
    g_language = LANGUAGE_JAPANESE;
    g_serviceType = ServiceJapan;
    // Static storage supplies the same zero initialization as the native global.
    static UIWindowMgr localized;
    g_language = language;
    g_serviceType = service;
    assert(localized.compactCompositionLayout && localized.loginGridY == 0);
    localized.retainedWindows.emplace(42, nullptr);
    localized.windowHistory.push_back(42);
    localized.DestroyAllWindows();
    assert(localized.retainedWindows.empty());
    assert(!localized.windowHistory.empty() && localized.windowHistory.front() == 42);
    assert(localized.windowVisibilityState == WINDOW_VISIBILITY_UNINITIALIZED);

    // Value-initializing an automatic manager would read indeterminate pointers
    // in ResetWindows. Construct in zeroed storage like the real singleton.
    alignas(UIWindowMgr) static unsigned char storage[sizeof(UIWindowMgr)];
    auto* owner = std::construct_at(reinterpret_cast<UIWindowMgr*>(storage));
    auto*& area = Singleton<CMiniPartyWndAreaMgr>::s_instance;
    area = new CMiniPartyWndAreaMgr;
    std::destroy_at(owner);
    assert(!area);
}
