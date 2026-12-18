"""Read-only floating persona dossier. No new registry or telemetry timer."""
from PyQt6 import sip
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
    QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget)


def open_inspector(inv, spec):
    from synth_prompt.ui.archetype_inventory import find_persona_image, render_persona_portrait
    from synth_prompt.ui.holy_grail_taxonomy import palette
    old = getattr(inv, '_persona_inspector', None)
    if old is not None and not sip.isdeleted(old):
        old.close()
    p = palette(inv._tokens)
    dlg = QDialog(inv.window())
    dlg.setWindowTitle('Ficha da persona — ' + spec.archetype)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dlg.setModal(False)
    dlg.setObjectName('personaInspector')
    dlg.setStyleSheet(f"QDialog#personaInspector {{background:{p['bg']};}} QLabel {{color:{p['fg']};background:transparent;}} QFrame#inspectorBody {{background:{p['surface']};border:1px solid {p['line']};border-radius:8px;}} QProgressBar {{background:{p['track']};border:0;border-radius:2px;}} QProgressBar::chunk {{background:{p['accent']};}} QPlainTextEdit {{background:{p['surface']};color:{p['fg']};border:1px solid {p['line']};}} QPushButton#inspectorOpen {{background:{p['accent']};color:{p['on']};padding:9px;border-radius:5px;font-weight:600;}}")
    root=QVBoxLayout(dlg); root.setContentsMargins(16,16,16,16);root.setSpacing(10)
    sc=QScrollArea();sc.setWidgetResizable(True);sc.setFrameShape(QFrame.Shape.NoFrame)
    body=QWidget(); content=QVBoxLayout(body); content.setSpacing(12)
    title=QLabel(spec.archetype);title.setWordWrap(True);title.setStyleSheet('font-size:24px;font-weight:600;');content.addWidget(title)
    desc=QLabel(spec.species_name+'\n'+spec.binomial);desc.setWordWrap(True);content.addWidget(desc)
    row=QHBoxLayout(); row.setSpacing(16)
    portrait=QLabel();portrait.setAlignment(Qt.AlignmentFlag.AlignCenter);portrait.setFixedSize(256,256)
    path=find_persona_image(spec);pix=QPixmap()
    if path:
        reader=QImageReader(str(path));reader.setAutoTransform(True);size=reader.size()
        if size.isValid():
            size.scale(512,512,Qt.AspectRatioMode.KeepAspectRatio);reader.setScaledSize(size)
        img=reader.read()
        if not img.isNull():pix=QPixmap.fromImage(img).scaled(256,256,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
    if pix.isNull():pix=render_persona_portrait(spec,accent_hex=p['accent'],bg_hex=p['surface'],size=256)
    portrait.setPixmap(pix);row.addWidget(portrait,0,Qt.AlignmentFlag.AlignTop)
    metrics=QVBoxLayout();metrics.setSpacing(4)
    for key,label in [('rigor','Rigor'),('listas','Listas'),('densidade','Densidade'),('critica','Crítica'),('pragmatismo','Pragmatismo'),('criatividade','Criatividade'),('seguranca','Segurança'),('profundidade','Profundidade')]:
        val=spec.knobs.get(key); lab=QLabel(f'{label}  ·  {val if val is not None else "—"}%');metrics.addWidget(lab)
        bar=QProgressBar();bar.setRange(0,100);bar.setValue(int(val or 0));bar.setTextVisible(False);bar.setFixedHeight(6);metrics.addWidget(bar)
    row.addLayout(metrics,1);content.addLayout(row)
    for text in (spec.taxonomy_path(),spec.tagline,'Módulos: '+', '.join(spec.default_tabs),'Origem: '+str(spec.source_zip)):
        lab=QLabel(text);lab.setWordWrap(True);lab.setTextFormat(Qt.TextFormat.PlainText);content.addWidget(lab)
    content.addWidget(QLabel('Diretiva operacional'))
    directive=QPlainTextEdit();directive.setReadOnly(True);directive.setPlainText(spec.system_directive);directive.setMinimumHeight(140);content.addWidget(directive)
    if spec.tactical_checklist:
        content.addWidget(QLabel('Checklist tático'))
        lab=QLabel('\n'.join('• '+str(x) for x in spec.tactical_checklist));lab.setTextFormat(Qt.TextFormat.PlainText);lab.setWordWrap(True);content.addWidget(lab)
    sc.setWidget(body);root.addWidget(sc,1)
    buttons=QHBoxLayout();buttons.addStretch();close=QPushButton('Fechar');close.clicked.connect(dlg.close);buttons.addWidget(close)
    launch=QPushButton('Abrir no cockpit');launch.setObjectName('inspectorOpen');buttons.addWidget(launch);root.addLayout(buttons)
    def activate():
        if sip.isdeleted(inv):return
        card=inv._cards.get(spec.id)
        if card is None or sip.isdeleted(card):
            dlg.close();return
        current=card.spec
        dlg.close()
        inv._ensure_hud_controller().record_activation(current)
        inv.taxon_activated.emit(current)
    launch.clicked.connect(activate)
    screen=inv.screen().availableGeometry();dlg.resize(min(760,screen.width()-32),min(760,screen.height()-48))
    inv._persona_inspector=dlg;dlg.show();dlg.raise_();dlg.activateWindow()
    return dlg
