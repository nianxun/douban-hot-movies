APP_QSS = """
QMainWindow, QWidget#CentralWidget {
    background-color: #F3F5F8;
    color: #1F2937;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}

QFrame#HeaderBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E5E7EB;
}

QLabel#LogoBadge {
    background-color: #00B51D;
    color: #FFFFFF;
    font-size: 16px;
    font-weight: 800;
    border-radius: 9px;
}

QLabel#AppTitle {
    font-size: 18px;
    font-weight: 700;
    color: #111827;
}

QLabel#AppSubTitle {
    font-size: 12px;
    color: #047857;
    background-color: #ECFDF5;
    border: 1px solid #A7F3D0;
    border-radius: 11px;
    padding: 3px 11px;
    font-weight: 600;
}

QPushButton#CityButton {
    background-color: #F9FAFB;
    border: 1px solid #D1D5DB;
    border-radius: 8px;
    padding: 6px 13px;
    font-size: 13px;
    font-weight: 600;
    color: #1F2937;
}
QPushButton#CityButton:hover {
    background-color: #F3F4F6;
    border-color: #9CA3AF;
}

QLineEdit#SearchInput {
    background-color: #F9FAFB;
    border: 1px solid #D1D5DB;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 13px;
    color: #111827;
    min-width: 210px;
}
QLineEdit#SearchInput:focus {
    background-color: #FFFFFF;
    border: 1.5px solid #00B51D;
}

QPushButton#PrimaryButton {
    background-color: #00B51D;
    border: none;
    border-radius: 8px;
    padding: 7px 15px;
    font-size: 13px;
    font-weight: 600;
    color: #FFFFFF;
}
QPushButton#PrimaryButton:hover {
    background-color: #009A18;
}
QPushButton#PrimaryButton:disabled {
    background-color: #9CA3AF;
}

QPushButton#SecondaryButton {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 8px;
    padding: 6px 13px;
    font-size: 13px;
    font-weight: 500;
    color: #374151;
}
QPushButton#SecondaryButton:hover {
    background-color: #F3F4F6;
    border-color: #9CA3AF;
}

QPushButton#ProxyActiveButton {
    background-color: #ECFDF5;
    border: 1px solid #10B981;
    border-radius: 8px;
    padding: 6px 13px;
    font-size: 13px;
    font-weight: 600;
    color: #047857;
}
QPushButton#ProxyActiveButton:hover {
    background-color: #D1FAE5;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: #CBD5E1;
    border-radius: 4px;
    min-height: 36px;
}
QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QFrame#MovieCard {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 13px;
}
QFrame#MovieCard:hover {
    border: 1.5px solid #00B51D;
    background-color: #FAFFFA;
}

QLabel#CardTitle {
    font-size: 14px;
    font-weight: 700;
    color: #111827;
}

QLabel#CardMeta {
    font-size: 12px;
    color: #6B7280;
}

QLabel#ScoreBadgeHigh {
    background-color: #FEF3C7;
    color: #B45309;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 12px;
    font-weight: 700;
}

QLabel#ScoreBadgeNormal {
    background-color: #ECFDF5;
    color: #047857;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 12px;
    font-weight: 700;
}

QLabel#ScoreBadgeEmpty {
    background-color: #F3F4F6;
    color: #6B7280;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 500;
}

QFrame#DetailPanel {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 16px;
}

QLabel#DetailTitle {
    font-size: 24px;
    font-weight: 700;
    color: #111827;
}

QLabel#DetailSubTitle {
    font-size: 14px;
    color: #6B7280;
}

QLabel#DetailScoreBig {
    font-size: 32px;
    font-weight: 800;
    color: #F59E0B;
}

QLabel#TagPill {
    background-color: #F3F4F6;
    color: #374151;
    border: 1px solid #E5E7EB;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
}

QLabel#SectionHeading {
    font-size: 16px;
    font-weight: 700;
    color: #111827;
}

QLabel#DetailIntro {
    font-size: 14px;
    line-height: 1.75;
    color: #374151;
}
"""
