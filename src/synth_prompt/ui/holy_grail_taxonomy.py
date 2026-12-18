"""Holy Grail: presentation adapter for the existing taxonomy, not a new registry."""
from __future__ import annotations
import os
# SYNTH_HG_POLISH_V3
CARD_WIDTH=244
# Vertical budget: margins 18 + header 24 + portrait 120 + text rows
# + action 26 + four gaps 16, with reserve for font metrics.
CARD_HEIGHT=300
PORTRAIT=120
# SYNTH_PERSONA_SURFACE_V1
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,
    QPushButton,QScrollArea,QProgressBar,QToolButton,QMenu,QSizePolicy,QBoxLayout)


def enabled():
    return os.getenv('SYNTH_TAXONOMY_LAYOUT','holy_grail').lower() != 'legacy'


def palette(tokens):
    t=tokens or {}
    if t.get('is_light') or t.get('id',t.get('skin_id')) == 'noir':
        return dict(bg='#e7e3d8',surface='#f8f6f0',side='#f0ede4',fg='#23221f',muted='#615d55',line='#d8d2c5',accent='#8d1f33',on='#ffffff',selected='#f3e8e8',track='#dfdcd3')
    return dict(bg=t.get('bg_deep','#152226'),surface=t.get('surface','#23373a'),side=t.get('bg','#19292d'),fg=t.get('text','#e2ebe7'),muted=t.get('muted','#a9bab5'),line=t.get('border','#425957'),accent=t.get('accent','#91c7b3'),on=t.get('accent_fg','#10221c'),selected=t.get('surface_alt','#30464a'),track=t.get('bg_deep','#152226'))


def heading(text):
    w=QLabel(text); w.setObjectName('hgHeading'); return w


def scroll(widget):
    s=QScrollArea();s.setWidgetResizable(True);s.setFrameShape(QFrame.Shape.NoFrame)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    s.setWidget(widget);return s


def mount(shell,page,vbox,top_glass,hdr_row,title,sub,proj_glass,mid_glass,nav_lay,nav_bar,tax_split,tcv,bot_glass,bh,btn_import_zip,btn_export_zip,btn_inquisitor,btn_proj_recent):
    inv=shell.archetype_inventory
    # SYNTH_HG_RECOVERY_V2: preserve hidden legacy QObject owners.
    # Qt layout removal is not deletion, but Python wrappers can lose ownership.
    # Keep explicit parents AND Python references throughout shell lifetime.
    shell._hg_legacy_owners = (proj_glass, bot_glass, top_glass, mid_glass)
    for w in (proj_glass, bot_glass):
        w.setParent(page)
        w.hide()
    # The family callbacks and recent-project actions still use these controls.
    # Park them under a stable hidden parent, independent of the old layouts.
    parking = QWidget(page)
    parking.setObjectName('hgLegacyParking')
    parking.hide()
    shell._hg_parking = parking
    for w in (shell.btn_toggle_family, shell.recent_proj_combo,
              btn_import_zip, btn_export_zip, btn_inquisitor, btn_proj_recent):
        w.hide()
        w.setParent(parking)
    shell._hg_legacy_controls = (shell.btn_toggle_family, shell.recent_proj_combo,
                                 btn_import_zip, btn_export_zip, btn_inquisitor, btn_proj_recent)
    for w in (top_glass, mid_glass):
        vbox.removeWidget(w)
    vbox.setContentsMargins(0,0,0,0);vbox.setSpacing(0)
    row=QHBoxLayout();row.setContentsMargins(0,0,0,0);row.setSpacing(0);vbox.addLayout(row,1)
    sidebar=QFrame();sidebar.setObjectName('hgSidebar');sidebar.setMinimumWidth(228);sidebar.setMaximumWidth(260)
    side=QVBoxLayout(sidebar);side.setContentsMargins(12,10,12,10);side.setSpacing(3)
    brand=heading('SYNTH Studio');brand.setStyleSheet('font-size: 16px; font-weight: 700;');side.addWidget(brand)
    side.addWidget(QLabel('Articulador Taxonômico'))
    hdr_row.removeWidget(shell.tax_search);shell.tax_search.setParent(sidebar);shell.tax_search.setMinimumWidth(0);shell.tax_search.setPlaceholderText('Buscar arquétipo ou espécie…');side.addWidget(shell.tax_search);shell.tax_search.show()
    side.addSpacing(9);side.addWidget(heading('NAVEGAÇÃO'))
    for b,label in ((shell.btn_mode_inventory,'Inventário rápido'),(shell.btn_mode_tree,'Árvore filogenética')):
        nav_bar.removeWidget(b);b.setParent(sidebar);b.setText(label);b.setObjectName('hgNav');side.addWidget(b);b.show()
    b=QPushButton('Cockpit');b.setObjectName('hgNav');b.clicked.connect(lambda: shell._show_cockpit());side.addWidget(b)
    side.addSpacing(8);side.addWidget(heading('FILOGENIA / CATEGORIAS'))
    inv._cat_layout.setDirection(QBoxLayout.Direction.TopToBottom);inv._cat_layout.setSpacing(2);inv._hg_category_host.setParent(sidebar);side.addWidget(inv._hg_category_host);inv._hg_category_host.show()
    side.addSpacing(8);side.addWidget(heading('OBJETIVOS'))
    inv._hg_objectives=QVBoxLayout();inv._hg_objectives.setSpacing(2);side.addLayout(inv._hg_objectives)
    inv._hg_shell=shell
    side.addStretch(1)
    modules=QToolButton();modules.setText('Bibliotecas e projetos');modules.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    menu=QMenu(modules);menu.addAction('Carregar / descarregar família',shell._toggle_selected_family_loaded);menu.addAction('Importar módulo (.zip)',shell._import_zip_dialog);menu.addAction('Exportar família (.zip)',shell._export_zip_dialog);menu.addAction('Inquisidor',shell._open_inquisitor_direct);modules.setMenu(menu);side.addWidget(modules)
    for text,method in [('Manual',shell._open_manual_dialog),('?  Tutorial',shell._open_tutorial_popup)]:
        b=QPushButton(text);b.setObjectName('hgNav');b.clicked.connect(method);side.addWidget(b)
    sc=scroll(sidebar);sc.setObjectName('hgSideScroll');sc.setMinimumWidth(244);sc.setMaximumWidth(272);row.addWidget(sc)
    center=QFrame();center.setObjectName('hgMain');cl=QVBoxLayout(center);cl.setContentsMargins(12,10,12,8);cl.setSpacing(8);row.addWidget(center,1)
    title.setText('SYNTH-PROMPT — Articulador Taxonômico');sub.setText('Reino › Filo › Ordem › Família › Arquétipo › Espécie');sub.setWordWrap(True)
    top_glass.setParent(center);top_glass.setObjectName('hgHeader');cl.addWidget(top_glass);top_glass.show()
    # Keep recent-project access in compact header; discard the legacy explanatory banner.
    proj_glass.hide();bot_glass.hide()
    recent=QToolButton();recent.setText('Projetos recentes');recent.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    recent_menu=QMenu(recent);recent.setMenu(recent_menu)
    def fill_recent():
        recent_menu.clear();combo=shell.recent_proj_combo
        for i in range(combo.count()):
            def open_at(checked=False,index=i):
                combo.setCurrentIndex(index);shell._open_selected_recent_project()
            recent_menu.addAction(combo.itemText(i),open_at)
    recent_menu.aboutToShow.connect(fill_recent);hdr_row.addWidget(recent)
    nav_bar.setContentsMargins(0,0,0,0)
    if hasattr(inv,'preview_bar'):inv.preview_bar.hide()
    inv.search_edit.setPlaceholderText('Filtrar personas por palavra-chave…');inv.new_persona_btn.setText('+ Nova persona');inv.new_persona_btn.setObjectName('hgPrimary')
    inv.grid.setSpacing(10);inv.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
    mid_glass.setParent(center);mid_glass.setObjectName('hgWorkspace');mid_glass.layout().setContentsMargins(0,0,0,0);cl.addWidget(mid_glass,1);mid_glass.show()
    # Right-side detail scrolls independently when the console is open.
    detail=QFrame();detail.setObjectName('hgDetail');detail.setMinimumWidth(310);detail.setMaximumWidth(390)
    dl=QVBoxLayout(detail);dl.setContentsMargins(9,9,9,9);dl.setSpacing(7)
    # Detach explicitly instead of relying on replaceWidget ownership transfer.
    old = shell.taxon_card
    if tax_split.indexOf(old) != 1:
        raise RuntimeError('Holy Grail: unexpected taxonomy splitter layout')
    old.setParent(detail)
    tax_split.insertWidget(1, detail)
    shell._hg_detail_owner = detail
    old.setObjectName('hgDetailBody');tcv.setContentsMargins(5,4,5,4);tcv.setSpacing(7)
    shell.card_knobs.setWordWrap(True)
    box=QFrame();box.setObjectName('hgKnobSignature');kl=QVBoxLayout(box);kl.setContentsMargins(0,4,0,0);kl.setSpacing(5);kl.addWidget(heading('ASSINATURA DE KNOBS'))
    shell._hg_bars={}
    for key,label in [('rigor','Rigor'),('listas','Listas'),('densidade','Densidade'),('critica','Crítica'),('pragmatismo','Pragmatismo'),('criatividade','Criatividade'),('seguranca','Segurança'),('profundidade','Profundidade')]:
        r=QHBoxLayout();r.addWidget(QLabel(label));r.addStretch();value=QLabel('—');r.addWidget(value);kl.addLayout(r)
        bar=QProgressBar();bar.setRange(0,100);bar.setTextVisible(False);bar.setFixedHeight(6);kl.addWidget(bar);shell._hg_bars[key]=(bar,value)
    shell._hg_signature=box;tcv.insertWidget(tcv.indexOf(shell.card_knobs)+1,box)
    dl.addWidget(scroll(old),1)
    cta=shell.btn_articulate
    if cta.parentWidget() and cta.parentWidget().layout():cta.parentWidget().layout().removeWidget(cta)
    cta.setParent(detail)
    cta.setMinimumSize(0,38);cta.setMaximumSize(16777215,46);cta.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed);cta.setStyleSheet('');cta.setText('Abrir persona no cockpit');cta.setObjectName('hgPrimary');dl.addWidget(cta);cta.show()
    tax_split.setStretchFactor(0,1);tax_split.setStretchFactor(1,0);tax_split.setSizes([850,320])
    # SYNTH_FINAL_CHROME_V1: collapse without deleting/reparenting the detail.
    from PyQt6.QtWidgets import QStyle
    detail_toggle=QToolButton(top_glass)
    detail_toggle.setObjectName('hgDetailToggle')
    detail_toggle.setText('Ficha')
    detail_toggle.setCheckable(True)
    detail_toggle.setChecked(True)
    detail_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    hdr_row.addWidget(detail_toggle)
    shell._hg_detail_toggle=detail_toggle
    shell._hg_detail_width=320
    def set_detail_open(opened):
        was_hidden=detail.isHidden()
        if not opened and not was_hidden:
            shell._hg_detail_width=max(310, detail.width())
        detail.setVisible(opened)
        if opened and was_hidden and tax_split.width()>390:
            width=min(390,max(310,shell._hg_detail_width))
            tax_split.setSizes([max(1,tax_split.width()-width),width])
        icon=QStyle.StandardPixmap.SP_ArrowRight if opened else QStyle.StandardPixmap.SP_ArrowLeft
        detail_toggle.setIcon(detail_toggle.style().standardIcon(icon))
        tip='Recolher ficha taxonômica' if opened else 'Expandir ficha taxonômica'
        detail_toggle.setToolTip(tip)
        detail_toggle.setAccessibleName(tip)
    detail_toggle.toggled.connect(set_detail_open)
    set_detail_open(True)
    shell.zip_status_lbl.setParent(center);shell.zip_status_lbl.setWordWrap(True);cl.addWidget(shell.zip_status_lbl);shell.zip_status_lbl.show()
    shell._hg_page=page
    from PyQt6 import sip
    for control in (shell.btn_toggle_family, shell.recent_proj_combo, shell.btn_articulate,
                    shell.taxon_card, inv, shell.phylo_tree):
        if sip.isdeleted(control):
            raise RuntimeError('Holy Grail: control lost its QObject owner during mount')
    apply_theme(shell,getattr(shell,'_skin_tokens',{}))


def update_detail(shell,spec=None):
    if not hasattr(shell,'_hg_signature'):return
    shell._hg_signature.setVisible(spec is not None);shell.card_knobs.setVisible(spec is None)
    shell.btn_articulate.setText('Abrir persona no cockpit' if shell.btn_articulate.isEnabled() else 'Carregue a família para abrir')
    if spec is None:return
    shell.card_title.setText(str(spec.archetype));shell.card_binomial.setText(f'{spec.species_name}\n{spec.binomial} · {spec.order}')
    shell.card_title.setStyleSheet('font-size: 17px; font-weight: 700;')
    knobs=spec.knobs
    for key,(bar,label) in shell._hg_bars.items():
        v=knobs.get(key);bar.setValue(max(0,min(100,int(v))) if v is not None else 0);label.setText(f'{v}%' if v is not None else '—')


def apply_theme(shell,tokens):
    if not hasattr(shell,'_hg_page'):return
    p=palette(tokens);bg,surface,side,fg,muted,line,accent,on,selected,track=(p[k] for k in ('bg','surface','side','fg','muted','line','accent','on','selected','track'))
    shell._hg_page.setStyleSheet(f'''QWidget#launcherPage,QFrame#hgMain,QFrame#hgWorkspace {{background:{bg};border:none;}}
QFrame#hgSidebar,QScrollArea#hgSideScroll {{background:{side};border:none;}}
QFrame#hgHeader,QFrame#hgDetailBody {{background:{surface};border:none;}}
QFrame#hgDetail {{background:{surface};border:1px solid {line};border-radius:9px;}}
QFrame#hgKnobSignature {{background:transparent;border:none;}}
QLabel {{background:transparent;border:none;color:{fg};}}
QLabel#launcherMuted,QLabel#hgHeading {{color:{muted};font-size:11px;}}
QLabel#hgHeading {{font-weight:700;}}
QPushButton,QToolButton {{background:transparent;color:{fg};border:1px solid transparent;border-radius:5px;padding:5px 7px;}}
QPushButton:hover,QToolButton:hover,QPushButton:checked {{background:{selected};border:1px solid {line};}}
QPushButton:focus,QToolButton:focus {{border:1px solid {accent};}}
QPushButton#hgNav {{text-align:left;min-height:18px;padding:3px 6px;font-weight:400;}}
QPushButton#hgPrimary {{background:{accent};color:{on};border:1px solid {accent};font-weight:700;}}
QPushButton#hgPrimary:disabled {{background:{track};color:{muted};border:1px solid {line};}}
QLineEdit,QComboBox {{background:{surface};color:{fg};border:1px solid {line};border-radius:5px;padding:4px 6px;}}
QScrollArea {{background:transparent;border:none;}}
QProgressBar {{background:{track};border:none;border-radius:2px;}}
QProgressBar::chunk {{background:{fg};border-radius:2px;}}
''')
    shell.card_title.setStyleSheet(f'font-size:17px;font-weight:700;color:{fg};')


# SYNTH_CARD_GRID_QA_V1

def _fit_two_lines(label, text, width):
    """Stable two-line text budget; full text remains in tooltip."""
    label.ensurePolished()
    fm = label.fontMetrics()
    words = str(text).split()
    line = []
    while words and fm.horizontalAdvance(' '.join(line + [words[0]])) <= width:
        line.append(words.pop(0))
    if not line and words:
        line.append(fm.elidedText(words.pop(0), Qt.TextElideMode.ElideRight, width))
    first = ' '.join(line)
    second = fm.elidedText(' '.join(words), Qt.TextElideMode.ElideRight, width)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(False)
    label.setFixedHeight(2 * fm.lineSpacing() + 2)
    label.setToolTip(str(text))
    label.setText(first + ('\n' + second if second else ''))


def set_card_width(card, width):
    width = max(1, int(width))
    card._hg_grid_width = width
    card.setFixedWidth(width)
    # Allow neither selection nor skin changes to negotiate a new width.
    available = max(1, width - 26)
    _fit_two_lines(card.name_lbl, getattr(card.spec, 'archetype', 'Persona'), available)
    _fit_two_lines(card.sub_lbl, getattr(card.spec, 'species_name', '') or getattr(card.spec, 'tagline', ''), available)


def style_card(card):
    from synth_prompt.ui.archetype_inventory import _short_kingdom
    from synth_prompt.ui.persona_card_surface import apply_surface
    apply_surface(card,palette(card._tokens),getattr(card,'_hg_grid_width',CARD_WIDTH),
                  CARD_HEIGHT,PORTRAIT,_short_kingdom(getattr(card.spec,'kingdom',''))[1],set_card_width)


def mount_objectives(controller):
    inv=controller._inv;bar=controller._bar
    if not hasattr(inv,'_hg_objectives'):return False
    bar.setProperty('hgCompact',True)
    root=bar.layout();old=root.takeAt(0).layout();grid=QGridLayout();grid.setContentsMargins(0,0,0,0);grid.setSpacing(3)
    while old.count():
        item=old.takeAt(0);w=item.widget()
        if w is not None and isinstance(w,QLabel):w.hide()
    for i,button in enumerate(list(bar._buttons.values())+[bar.btn_top3,bar.btn_pick_top]):
        grid.addWidget(button,i//2,i%2);button.setMinimumWidth(0)
    grid.setColumnStretch(0,1);grid.setColumnStretch(1,1)
    bar.btn_pick_top.setText('Selecionar #1')
    root.insertLayout(0,grid);bar.hint_lbl.hide();bar.stats_lbl.setWordWrap(True);root.setContentsMargins(0,0,0,0)
    bar.setParent(inv._hg_objectives.parentWidget());inv._hg_objectives.addWidget(bar);bar.show()
    bar.objective_changed.connect(lambda _oid:inv._hg_shell._set_nav_mode(0))
    return True


def style_objectives(bar,is_light):
    p=palette({'is_light':is_light});bar.setStyleSheet(f'''QFrame#objectiveFilterBar {{background:transparent;border:none;}} QLabel {{color:{p['muted']};font-size:10px;}} QPushButton {{background:{p['surface']};color:{p['fg']};border:1px solid {p['line']};border-radius:4px;font-size:10px;font-weight:400;padding:3px 3px;}} QPushButton:checked {{background:{p['selected']};border-color:{p['accent']};}}''')
