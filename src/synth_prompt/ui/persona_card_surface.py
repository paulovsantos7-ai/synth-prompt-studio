"""Static, high-DPI material treatment for Holy Grail cards."""
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QSizePolicy


def _gradient(rect, stops):
    g = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for pos, color in stops:
        g.setColorAt(pos, QColor(color))
    return g


def framed_portrait(card, p, size, light):
    from synth_prompt.ui.archetype_inventory import find_persona_image, render_persona_portrait
    path = find_persona_image(card.spec)
    try:
        stamp = path.stat().st_mtime_ns if path else 0
    except OSError:
        path, stamp = None, 0
    key = (str(path), stamp, size, light, p['surface'], p['accent'])
    if getattr(card, '_hg_material_portrait_key', None) == key:
        return
    n = size * 2
    out = QPixmap(n, n)
    out.fill(Qt.GlobalColor.transparent)
    qp = QPainter(out)
    try:
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        shadow = QRectF(5, 8, n-10, n-10)
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(QColor(0,0,0,65 if light else 130))
        qp.drawRoundedRect(shadow, 21, 21)
        frame = QRectF(4, 2, n-10, n-10)
        stops = [(0,'#ffffff'),(.23,'#a7a59a'),(.49,'#e2e0d7'),(.74,'#85857d'),(1,'#d4d0c4')] if light else [(0,'#91a4a7'),(.25,'#3d5055'),(.53,'#18272c'),(.78,'#64777b'),(1,'#26383d')]
        qp.setBrush(_gradient(frame, stops))
        qp.setPen(QPen(QColor('#a5a296' if light else '#111b1e'), 1.5))
        qp.drawRoundedRect(frame, 22, 22)
        aperture = frame.adjusted(7,7,-7,-7)
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(QColor('#121b20'))
        qp.drawRoundedRect(aperture, 15, 15)
        clip = QPainterPath(); clip.addRoundedRect(aperture.adjusted(1,1,-1,-1), 14,14)
        qp.save(); qp.setClipPath(clip)
        image = None
        if path:
            rd = QImageReader(str(path)); rd.setAutoTransform(True)
            sz = rd.size()
            if sz.isValid() and sz.width()*sz.height() <= 48_000_000:
                sz.scale(n*2,n*2,Qt.AspectRatioMode.KeepAspectRatio); rd.setScaledSize(sz)
                image = rd.read()
        if image is not None and not image.isNull():
            w,h = image.width(),image.height()
            side = min(w,h)
            qp.drawImage(aperture,image,QRectF((w-side)/2,(h-side)/2,side,side))
        else:
            pix = render_persona_portrait(card.spec,accent_hex=p['accent'],bg_hex=p['surface'],size=size,selected=False)
            qp.drawPixmap(aperture,pix,QRectF(0,0,pix.width(),pix.height()))
        qp.restore()
        qp.setBrush(Qt.BrushStyle.NoBrush)
        qp.setPen(QPen(QColor(255,255,255,155 if light else 95),1.3))
        qp.drawRoundedRect(aperture,15,15)
    finally:
        qp.end()
    out.setDevicePixelRatio(2)
    # Keep the source raster: QLabel.pixmap() may return a logical-size copy.
    card._hg_material_portrait_source = out
    card.portrait_lbl.setPixmap(out)
    card._hg_material_portrait_key=key


def apply_surface(card, p, width, height, portrait, category, fit):
    light = bool(card._tokens.get('is_light') or card._tokens.get('id',card._tokens.get('skin_id'))=='noir')
    active=card._selected
    if light:
        top,bottom,rim,chip = ('#fffcf7','#eeeae0','#b9b5aa','#e9e5da')
        if active: top,bottom='#fff4f2','#ebdce0'
    else:
        top,bottom,rim,chip = ('#34484e','#19292e','#617478','#17262b')
        if card._tokens.get('id',card._tokens.get('skin_id'))=='poiesis':
            top,bottom,rim,chip='#3c5066','#1e2d42','#7c91a7','#25364c'
        if active: top,bottom=p['selected'],p['surface']
    card.setFixedHeight(height)
    card.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
    lay=card.layout(); lay.setContentsMargins(11,9,11,9); lay.setSpacing(4)
    card.dot_lbl.hide(); card.accent_bar.hide()
    # SYNTH_PERSONA_CARD_V2: data stay in inspector and detail panel.
    card.dna_lbl.hide()
    btn = card.copy_prompt_btn
    btn.show()
    btn.setStyleSheet(f"""QPushButton#personaQuickCopy {{background:{chip};color:{p['fg']};border:1px solid {rim};border-radius:6px;padding:2px 6px;font-size:11px;font-weight:600;}}
        QPushButton#personaQuickCopy:hover, QPushButton#personaQuickCopy:focus {{background:{p['accent']};color:{p['on']};border:1px solid {p['accent']};}}
        QPushButton#personaQuickCopy:pressed {{background:{p['selected']};color:{p['fg']};}}""")
    if not getattr(card,'_hg_material_header',False):
        row=lay.itemAt(0).layout()
        row.setStretch(1,0); row.insertStretch(2,1)
        card.kingdom_lbl.setSizePolicy(QSizePolicy.Policy.Maximum,QSizePolicy.Policy.Fixed)
        card._hg_material_header=True
    # Reserve a consistent header height even when the selection badge is hidden.
    card.kingdom_lbl.setFixedHeight(24)
    card.active_badge.setFixedHeight(24)
    badge_policy = card.active_badge.sizePolicy()
    badge_policy.setRetainSizeWhenHidden(True)
    card.active_badge.setSizePolicy(badge_policy)
    card.portrait_lbl.setFixedSize(portrait,portrait)
    card.portrait_lbl.setStyleSheet('background:transparent;border:none;padding:0;')
    card.kingdom_lbl.setText(category)
    card.active_badge.setText('SELEC.')
    border=p['accent'] if active else rim
    card.setStyleSheet(f'''QFrame#inventorySlot {{background:qlineargradient(x1:0,y1:0,x2:0.22,y2:1,stop:0 {top},stop:1 {bottom});border:1px solid {border};border-radius:10px;}} QFrame#inventorySlot:hover {{border:1px solid {p['accent']};}}''')
    for label, css in (
        (card.kingdom_lbl,f"background:{chip};color:{p['fg']};border:1px solid {rim};border-radius:6px;padding:2px 5px;font-size:10px;"),
        (card.active_badge,f"background:{p['accent']};color:{p['on']};border:none;border-radius:4px;padding:2px 5px;font-size:9px;"),
        (card.name_lbl,f"background:transparent;border:none;padding:0;color:{p['fg']};font-size:13px;font-weight:700;"),
        (card.sub_lbl,f"background:transparent;border:none;padding:0;color:{p['muted']};font-size:11px;font-weight:400;"),
        (card.dna_lbl,f"background:{chip};border:1px solid {rim};border-radius:6px;padding:2px 3px;color:{p['fg']};font-size:10px;font-weight:500;font-family:monospace;"),
    ):
        label.setStyleSheet(css)
    fit(card,width)
    card.setToolTip('Clique para selecionar · Duplo clique para inspecionar')
    framed_portrait(card,p,portrait,light)
