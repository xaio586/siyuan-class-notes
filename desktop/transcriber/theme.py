"""Native ttk adaptation of MessageHub's unified warm workbench theme.

Reference: Eagle-Xu0213/MessageHub, workbench.css @ 35147aa.
No browser, stylesheet runtime or additional UI dependency is required.
"""
from tkinter import ttk

COLORS = {
    'bg': '#fbfaf7', 'surface': '#fffefa', 'soft': '#f4f1eb',
    'rail': '#f3f0e9', 'ink': '#28241f', 'sub': '#625c54',
    'line': '#e4ded4', 'line_strong': '#d2c9bb',
    'accent': '#a44c32', 'accent_soft': '#f6e8e0',
    'good': '#3e694f', 'urgent': '#a13d39', 'warn': '#80551e',
}


def apply_theme(root):
    c = COLORS
    root.configure(background=c['bg'])
    root.option_add('*Listbox.background', c['surface'])
    root.option_add('*Listbox.foreground', c['ink'])
    root.option_add('*Listbox.selectBackground', c['accent_soft'])
    root.option_add('*Listbox.selectForeground', c['ink'])
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', font=('Microsoft YaHei UI', 10), background=c['bg'], foreground=c['ink'])
    for name, color in [('TFrame', c['bg']), ('Card.TFrame', c['surface']), ('Rail.TFrame', c['rail'])]:
        style.configure(name, background=color)
    style.configure('Panel.TFrame', background=c['surface'], borderwidth=1, relief='solid', bordercolor=c['line'])
    style.configure('Card.TFrame', borderwidth=0, relief='flat')
    for name, bg, fg, font in [
        ('TLabel', c['bg'], c['ink'], ('Microsoft YaHei UI', 10)),
        ('Muted.TLabel', c['bg'], c['sub'], ('Microsoft YaHei UI', 9)),
        ('Title.TLabel', c['bg'], c['ink'], ('SimSun', 25, 'bold')),
        ('Card.TLabel', c['surface'], c['ink'], ('Microsoft YaHei UI', 10)),
        ('Section.TLabel', c['surface'], c['ink'], ('Microsoft YaHei UI', 11, 'bold')),
        ('CardMuted.TLabel', c['surface'], c['sub'], ('Microsoft YaHei UI', 9)),
        ('Rail.TLabel', c['rail'], c['sub'], ('Microsoft YaHei UI', 9)),
        ('Brand.TLabel', c['rail'], c['ink'], ('SimSun', 18, 'bold')),
        ('RailTitle.TLabel', c['rail'], c['ink'], ('Microsoft YaHei UI', 10, 'bold')),
        ('Nav.TLabel', c['surface'], c['accent'], ('Microsoft YaHei UI', 10, 'bold')),
    ]:
        style.configure(name, background=bg, foreground=fg, font=font)
    style.configure('TButton', padding=(11, 7), background=c['surface'], foreground=c['ink'],
                    borderwidth=1, bordercolor=c['line'], focusthickness=2, focuscolor=c['accent'])
    style.map('TButton', background=[('disabled', c['soft']), ('pressed', c['accent_soft']), ('active', c['soft'])],
              foreground=[('disabled', '#91897e')], bordercolor=[('focus', c['accent']), ('active', c['line_strong'])])
    style.configure('Accent.TButton', background=c['accent'], foreground=c['surface'], bordercolor=c['accent'])
    style.map('Accent.TButton', background=[('disabled', c['line']), ('pressed', '#783721'), ('active', '#8d4029')],
              foreground=[('disabled', c['sub']), ('!disabled', c['surface'])],
              bordercolor=[('disabled', c['line']), ('!disabled', c['accent'])])
    for name in ('TEntry', 'TCombobox'):
        style.configure(name, padding=(8, 7), fieldbackground=c['surface'], foreground=c['ink'],
                        background=c['soft'], bordercolor=c['line'], lightcolor=c['line'], darkcolor=c['line'],
                        arrowcolor=c['sub'], selectbackground=c['accent_soft'], selectforeground=c['ink'])
        style.map(name, fieldbackground=[('readonly', c['surface']), ('disabled', c['soft'])],
                  bordercolor=[('focus', c['accent'])], foreground=[('disabled', c['sub'])])
    style.configure('Treeview', rowheight=32, background=c['surface'], fieldbackground=c['surface'],
                    foreground=c['ink'], borderwidth=0, relief='flat')
    style.configure('Treeview.Heading', padding=(8, 7), font=('Microsoft YaHei UI', 9, 'bold'),
                    background=c['soft'], foreground=c['sub'], relief='flat', borderwidth=0)
    style.map('Treeview', background=[('selected', c['accent_soft'])], foreground=[('selected', c['ink'])])
    style.map('Treeview.Heading', background=[('active', c['soft'])])
    style.configure('TScrollbar', background=c['line_strong'], troughcolor=c['surface'],
                    borderwidth=0, arrowsize=12, arrowcolor=c['sub'])
    style.configure('TProgressbar', background=c['accent'], troughcolor=c['line'], borderwidth=0, thickness=5)
    style.configure('TSeparator', background=c['line'])
    return style
