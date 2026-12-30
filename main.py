import sys

from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication

from giao_dien.landing import Landing


def studio_palette():
    palette = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#101010",
        QPalette.ColorRole.WindowText: "#f2f2f2",
        QPalette.ColorRole.Base: "#171717",
        QPalette.ColorRole.AlternateBase: "#242424",
        QPalette.ColorRole.Text: "#f2f2f2",
        QPalette.ColorRole.PlaceholderText: "#adadad",
        QPalette.ColorRole.Button: "#242424",
        QPalette.ColorRole.ButtonText: "#f2f2f2",
        QPalette.ColorRole.Highlight: "#dc952f",
        QPalette.ColorRole.HighlightedText: "#101010",
        QPalette.ColorRole.ToolTipBase: "#242424",
        QPalette.ColorRole.ToolTipText: "#f2f2f2",
        QPalette.ColorRole.Link: "#edab4b",
        QPalette.ColorRole.LinkVisited: "#edab4b",
    }
    for role, color in colors.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor("#929292"))
    return palette


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setPalette(studio_palette())
    app.setFont(QFont("Segoe UI", 10))
    landing = Landing()
    landing.show()
    sys.exit(app.exec())
