"""Nuz' views for PopTracker v0.36.0 (C267, after Piway's Nuz' Studio S07 probe).

Adds one thing to PopTracker: with NUZ_VIEWS="key1,key2,..." in the environment, it opens one extra window per pack
layout key, titled "PopTracker view: <key>", each showing that layout of the SAME tracker (one pack, one Lua state, one
Archipelago connection): a click in one view shows in all of them, and map tabs follow the player in every view.
The all-in-one window (apworld one_window.py) docks these windows like the others. Without NUZ_VIEWS, PopTracker is
unchanged. PopTracker is GPL-3.0: this patch and the build steps (README.md) are published with any build we ship.

Usage: py -3 patch_poptracker.py <clean PopTracker v0.36.0 checkout>
"""
import subprocess
import sys
from pathlib import Path

REVISION = '575ee4b29be8e555b7bfa4895e4206f246b399be'   # tag v0.36.0

VIEW_CLASS = r'''
// --- Nuz' views (NUZ_VIEWS): extra windows showing one layout each of the same tracker ---
namespace Ui {
class NuzViewWindow final : public TrackerWindow {
public:
    static constexpr const char* PREFIX = "PopTracker view: ";
    NuzViewWindow(const char* title, SDL_Surface* icon, const Position& pos, const Size& size, const WindowConfig& config)
        : TrackerWindow(title, icon, pos, {size.width < 1 ? 320 : size.width, size.height < 1 ? 240 : size.height}, config),
          _key(std::string(title).substr(std::char_traits<char>::length(PREFIX))) {}
    void setTracker(Tracker* tracker) override
    {
        if (_tooltipTracker && !_tooltipItemId.empty()) _tooltipTracker->getItemById(_tooltipItemId).onChange -= this;
        _tooltipItemId.clear();
        _tooltipTracker = tracker;
        showTooltip(nullptr);
        TrackerWindow::setTracker(tracker, _key);
        if (tracker) setTitle(_baseTitle);   // keep "PopTracker view: <key>" (the dock finds the window by it)
        // C273: these windows have no toolbar where PopTracker writes the hovered item's name, so show it as a
        // tooltip after the usual delay (same code as PopTracker's settings popup)
        if (_view && tracker) {
            _view->onItemTooltip += {this, [this, tracker](void*, const std::string& itemid) {
                if (!_tooltipItemId.empty()) tracker->getItemById(_tooltipItemId).onChange -= this;
                _tooltipItemId.clear();
                const auto& text = itemid.empty() ? std::string() : itemText(tracker, itemid);
                if (text.empty()) {
                    showTooltip(nullptr);
                    return;
                }
                showTooltip(text);
                _tooltipItemId = itemid;
                tracker->getItemById(itemid).onChange += {this, [this, tracker, itemid](void*) {
                    if (auto tooltip = dynamic_cast<Tooltip*>(_tooltip)) {
                        tooltip->setText(itemText(tracker, itemid));
                        tooltip->setSize(tooltip->getMinSize());
                    }
                }};
            }};
        }
    }
private:
    static std::string itemText(Tracker* tracker, const std::string& itemid)
    {
        const auto& item = tracker->getItemById(itemid);
        return (item.getBaseItem().empty() || item.getState()) ?
            item.getCurrentName() : tracker->getItemByCode(item.getBaseItem()).getCurrentName();
    }
    std::string _key;
    std::string _tooltipItemId;
    Tracker* _tooltipTracker = nullptr;
};
} // namespace Ui

static std::vector<std::string> nuzViewKeys()
{
    std::vector<std::string> keys;
    const char* env = getenv("NUZ_VIEWS");
    if (!env) return keys;
    std::string s = env, cur;
    for (char c : s + ",") {
        if (c == ',') { if (!cur.empty() && keys.size() < 16) keys.push_back(cur); cur.clear(); }
        else if (isalnum((unsigned char)c) || c == '_' || c == '-' || c == ':' || c == ' ') cur += c;
    }
    return keys;
}

void PopTracker::nuzOpenViews()
{
#ifndef __EMSCRIPTEN__
    if (!_tracker || !_ui) return;
    int i = 0;
    for (const auto& key : nuzViewKeys()) {
        std::string title = std::string(Ui::NuzViewWindow::PREFIX) + key;
        Ui::Position pos = (_win ? _win->getPosition() : Ui::Position{40, 40}) + Ui::Size{24 * (i + 1), 24 * (i + 1)};
        auto* w = _ui->createWindow<Ui::NuzViewWindow>(title.c_str(), nullptr, pos, {420, 320});
        w->setTracker(_tracker);
        _nuzViews.push_back(w);
        ++i;
    }
#endif
}

void PopTracker::nuzCloseViews()
{
    auto views = _nuzViews;
    _nuzViews.clear();
    for (auto* w : views) {
        w->setTracker(nullptr);
        _ui->destroyWindow(w);
    }
}
// --- end of Nuz' views ---
'''


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'unexpected PopTracker source around {old!r}')
    return text.replace(old, new)


def patch(root: Path):
    git = lambda *a: subprocess.check_output(['git', *a], cwd=root, text=True).strip()
    if git('rev-parse', 'HEAD') != REVISION or git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('use a clean checkout of PopTracker v0.36.0')
    h = root / 'src' / 'poptracker.h'
    c = root / 'src' / 'poptracker.cpp'
    hs = h.read_text(encoding='utf-8')
    hs = replace_once(hs, '    Ui::BroadcastWindow *_broadcast = nullptr;',
                      '    Ui::BroadcastWindow *_broadcast = nullptr;\n'
                      '    std::vector<Ui::TrackerWindow*> _nuzViews;   // Nuz\' views (NUZ_VIEWS)\n'
                      '    void nuzOpenViews();\n    void nuzCloseViews();')
    cs = c.read_text(encoding='utf-8')
    cs = replace_once(cs, '#include "ui/broadcastwindow.h"\n',
                      '#include "ui/broadcastwindow.h"\n#include "uilib/tooltip.h"\n#include <vector>\n#include <algorithm>\n')
    cs = replace_once(cs, 'void PopTracker::showBroadcast()', VIEW_CLASS + '\nvoid PopTracker::showBroadcast()')
    # a view closed by the player (or by the window manager) is forgotten
    cs = replace_once(cs, '        if (win == _broadcast) {\n            _broadcast = nullptr;\n        }',
                      '        if (win == _broadcast) {\n            _broadcast = nullptr;\n        }\n'
                      '        _nuzViews.erase(std::remove(_nuzViews.begin(), _nuzViews.end(), win), _nuzViews.end());')
    # before the tracker is deleted (pack reload, exit): drop the views
    cs = replace_once(cs, '    // remove references before deleting _tracker\n    if (_win) _win->setTracker(nullptr);',
                      '    // remove references before deleting _tracker\n    nuzCloseViews();\n    if (_win) _win->setTracker(nullptr);')
    # after the main window got the new tracker: open the views
    cs = replace_once(cs, '    printf("Updating UI\\n");\n    _win->setTracker(_tracker);',
                      '    printf("Updating UI\\n");\n    _win->setTracker(_tracker);\n    nuzOpenViews();')
    h.write_text(hs, encoding='utf-8')
    c.write_text(cs, encoding='utf-8')


if __name__ == '__main__':
    patch(Path(sys.argv[1]))
    print('patched')
