"""Application CSS theme matching the minimalist white canvas and pure black dock."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk

APP_CSS = """
window, .app-window {
    background-color: #FFFFFF;
    color: #111111;
}

.mode-selector-page {
    background-color: #FFFFFF;
}

.mode-title {
    font-size: 28px;
    font-weight: 700;
    color: #0A0A0A;
    letter-spacing: -0.5px;
}

.mode-subtitle {
    font-size: 14px;
    color: #666666;
}

.mode-card {
    background-color: #FAFAFA;
    border: 1.5px solid #E5E5E5;
    border-radius: 20px;
    padding: 28px 26px;
    transition: all 150ms ease;
}

.mode-card:hover {
    background-color: #FFFFFF;
    border-color: #000000;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.08);
}

.mode-card-title {
    font-size: 18px;
    font-weight: 700;
    color: #0A0A0A;
}

.mode-card-desc {
    font-size: 13px;
    color: #555555;
}

.secondary-pill-btn {
    background-color: #F3F3F3;
    color: #111111;
    border: 1px solid #E2E2E2;
    border-radius: 999px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
}

.secondary-pill-btn:hover {
    background-color: #E8E8E8;
    border-color: #CCCCCC;
}

/* Pure black dock centered at the lower bottom (exact 56px total height, flat no shadow) */
.black-dock {
    background-color: #000000;
    border-radius: 999px;
    padding: 8px 12px;
    min-height: 56px;
}

.dock-tooltip-pill {
    background-color: #F7F7F7;
    color: #111111;
    border: 1px solid #E4E4E4;
    border-radius: 999px;
    padding: 5px 14px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.dock-tool-btn {
    background-color: transparent;
    color: #FFFFFF;
    border: none;
    border-radius: 999px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}

.dock-tool-btn:hover {
    background-color: #1E1E1E;
}

.dock-tool-btn.active {
    background-color: #FFFFFF;
    color: #000000;
}

.dock-zoom-pill {
    background-color: #161616;
    color: #FFFFFF;
    border: 1px solid #2A2A2A;
    border-radius: 999px;
    padding: 0 14px;
    min-height: 40px;
    font-size: 12px;
    font-weight: 600;
}

.dock-zoom-pill:hover {
    background-color: #242424;
}

.dock-separator {
    background-color: #2B2B2B;
    min-width: 1px;
    min-height: 22px;
    margin: 0 4px;
}

.dock-action-btn {
    background-color: #1C1C1C;
    color: #FFFFFF;
    border: 1px solid #303030;
    border-radius: 999px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}

.dock-action-btn:hover {
    background-color: #303030;
}

.matrix-dock-btn {
    background-color: #181818;
    color: #FFFFFF;
    border: 1px solid #2D2D2D;
    border-radius: 999px;
    padding: 0 15px;
    min-height: 40px;
    font-size: 12px;
    font-weight: 600;
}

.matrix-dock-btn:hover {
    background-color: #2A2A2A;
}

.matrix-dock-primary {
    background-color: #FFFFFF;
    color: #000000;
    border: none;
    border-radius: 999px;
    padding: 0 16px;
    min-height: 40px;
    font-size: 12px;
    font-weight: 700;
}

.matrix-dock-primary:hover {
    background-color: #EAEAEA;
}

/* Bottom-left Utilities toggle button & Bottom-right Undo/Redo pill — flat no shadow */
button.utilities-btn,
togglebutton.utilities-btn {
    background-color: #000000;
    color: #FFFFFF;
    border: none;
    border-radius: 999px;
    padding: 0 20px;
    min-height: 56px;
    font-size: 13px;
    font-weight: 600;
}

button.utilities-btn:hover,
togglebutton.utilities-btn:hover,
togglebutton.utilities-btn:checked {
    background-color: #1A1A1A;
}

.undo-redo-dock {
    background-color: #000000;
    border-radius: 999px;
    padding: 5px 8px;
    min-height: 48px;
}

.graph-border-frame {
    border: 2.5px solid #000000;
    border-radius: 14px;
    background-color: #FFFFFF;
}

.graph-overlay-icon-btn {
    background-color: #000000;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    min-width: 36px;
    min-height: 36px;
    padding: 0;
}

.graph-overlay-icon-btn:hover {
    background-color: #222222;
}

.icon-action-btn {
    background-color: #F4F4F4;
    color: #111111;
    border: 1px solid #DCDCDC;
    border-radius: 10px;
    min-width: 36px;
    min-height: 36px;
    padding: 0 10px;
}

.icon-action-btn:hover {
    background-color: #E9E9E9;
    border-color: #BDBDBD;
}

.undo-redo-btn {
    background-color: transparent;
    color: #FFFFFF;
    border: none;
    border-radius: 999px;
    min-width: 36px;
    min-height: 36px;
    padding: 0;
}

.undo-redo-btn:hover:not(:disabled) {
    background-color: #1E1E1E;
}

.undo-redo-btn:disabled {
    opacity: 0.35;
}

.utilities-sidebar {
    background-color: #FFFFFF;
    border-top: none;
    border-bottom: none;
    border-left: none;
    border-right: 1px solid #E5E5E5;
    border-radius: 0px;
    box-shadow: 8px 0 30px rgba(0, 0, 0, 0.09);
}

.sidebar-close-btn {
    background-color: transparent;
    border: none;
    border-radius: 999px;
    min-width: 32px;
    min-height: 32px;
    padding: 0;
}

.sidebar-close-btn:hover {
    background-color: #F0F0F0;
}

.status-pill {
    background-color: rgba(255, 255, 255, 0.94);
    color: #222222;
    border: 1px solid #E4E4E4;
    border-radius: 999px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
}

.doc-badge-pill {
    background-color: #FAFAFA;
    color: #111111;
    border: 1.5px solid #E4E4E4;
    border-radius: 999px;
    padding: 3px 14px 3px 12px;
    min-height: 36px;
}

.doc-badge-pill:focus-within {
    background-color: #FFFFFF;
    border-color: #000000;
}

entry.doc-name-entry {
    background: transparent;
    border: none;
    box-shadow: none;
    padding: 0 4px;
    min-height: 24px;
    font-size: 12.5px;
    font-weight: 700;
    color: #111111;
}

.doc-mode-tag {
    font-size: 11.5px;
    font-weight: 600;
    color: #666666;
}

.popover-menu-btn {
    background-color: transparent;
    color: #111111;
    border-radius: 10px;
    padding: 7px 10px;
    font-size: 13px;
}

.popover-menu-btn:hover {
    background-color: #F2F2F2;
}

.popover-doc-active {
    background-color: #F0F4FF;
    color: #0F3CC9;
    font-weight: 700;
    border-radius: 10px;
    padding: 7px 10px;
    font-size: 13px;
}

.dialog-card {
    background-color: #FAFAFA;
    border: 1px solid #E6E6E6;
    border-radius: 16px;
    padding: 18px;
}

.badge-pill {
    background-color: #111111;
    color: #FFFFFF;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}

.badge-muted {
    background-color: #EAEAEA;
    color: #444444;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}

.badge-warn {
    background-color: #FEF3C7;
    color: #92400E;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}
"""


def apply_app_theme() -> None:
    """Register the global CSS provider for the GTK4 application."""
    provider = Gtk.CssProvider()
    provider.load_from_data(APP_CSS.encode("utf-8"))
    display = Gdk.Display.get_default()
    if display is not None:
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
