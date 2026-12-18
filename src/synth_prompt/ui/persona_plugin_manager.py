"""Plugin Manager: explicit installation, export and reversible archival."""
from pathlib import Path
from PyQt6.QtCore import Qt, QBuffer, QByteArray, QIODevice
from PyQt6.QtGui import QImageReader
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QTreeWidget,QTreeWidgetItem,QPushButton,QFileDialog,QMessageBox,QInputDialog,QHeaderView)
from synth_prompt.core import persona_plugins as plugins


def open_manager(shell):
    from synth_prompt.ui.archetype_inventory import find_persona_image
    dlg=QDialog(shell);dlg.setWindowTitle('SYNTH / Persona Plugin Manager');dlg.resize(850,560)
    root=QVBoxLayout(dlg)
    heading=QLabel('PERSONA PLUGINS  /  Library');heading.setStyleSheet('font-size:20px;font-weight:600;');root.addWidget(heading)
    info=QLabel('Pacotes declarativos .persona · Arquivar oculta do inventário, mas mantém projetos existentes.');info.setWordWrap(True);root.addWidget(info)
    search=QLineEdit();search.setPlaceholderText('Filtrar por nome ou ID…');root.addWidget(search)
    tree=QTreeWidget();tree.setRootIsDecorated(False);tree.setHeaderLabels(['Persona','ID','Origem','Versão','Estado']);root.addWidget(tree,1)
    tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
    for i in range(1,5):tree.header().setSectionResizeMode(i,QHeaderView.ResizeMode.ResizeToContents)
    row=QHBoxLayout();root.addLayout(row)
    buttons={}
    for key,text in [('import','Instalar .persona…'),('export','Exportar…'),('archive','Arquivar'),('restore','Restaurar'),('close','Fechar')]:
        buttons[key]=QPushButton(text);row.addWidget(buttons[key])
    changed=False
    def selected():
        item=tree.currentItem();return item.data(0,Qt.ItemDataRole.UserRole) if item else None
    def refresh():
        keep=selected();tree.clear();hidden=plugins.archived_ids();needle=search.text().casefold()
        for spec in shell.registry.all_taxa():
            if needle not in (spec.archetype+' '+spec.id).casefold():continue
            installed=spec.source_zip=='persona:'+spec.id
            version='—'
            if installed:
                version=plugins.read(plugins.library_dir()/'installed'/f'{spec.id}.persona')[0]['version']
            item=QTreeWidgetItem([spec.archetype,spec.id,'Plugin' if installed else ('Nativa' if spec.source_zip=='builtin' else str(spec.source_zip)),version,'Arquivada' if spec.id in hidden else 'Disponível'])
            item.setData(0,Qt.ItemDataRole.UserRole,spec.id);tree.addTopLevelItem(item)
            if spec.id==keep:tree.setCurrentItem(item)
        if tree.currentItem() is None and tree.topLevelItemCount():tree.setCurrentItem(tree.topLevelItem(0))
        sync()
    def sync():
        sid=selected();archived=bool(sid and sid in plugins.archived_ids())
        buttons['export'].setEnabled(bool(sid));buttons['archive'].setEnabled(bool(sid) and not archived);buttons['restore'].setEnabled(archived)
    def guard(fn):
        def run(*_):
            try:fn()
            except Exception as exc:QMessageBox.warning(dlg,'Persona Plugin Manager',str(exc))
        return run
    def do_import():
        nonlocal changed
        name,_=QFileDialog.getOpenFileName(dlg,'Instalar persona','','Persona (*.persona)')
        if not name:return
        manifest,spec,portrait=plugins.read(name)
        if portrait is not None:
            from PyQt6.QtGui import QImage
            if QImage.fromData(portrait,'PNG').isNull():raise ValueError('Não foi possível decodificar o retrato PNG.')
        ans=QMessageBox.question(dlg,'Instalar plugin',f'Instalar {spec.archetype} ({spec.id}) versão {manifest["version"]}?\nO pacote contém diretivas de texto de terceiros. Revise a procedência antes de usar.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if ans!=QMessageBox.StandardButton.Yes:return
        plugins.install(name,[s.id for s in shell.registry.all_taxa()]);changed=True;shell.registry.reload_all();refresh()
    def do_export():
        spec=shell.registry.get(selected())
        if spec is None:return
        version='1.0.0'
        if spec.source_zip=='persona:'+spec.id:version=plugins.read(plugins.library_dir()/'installed'/f'{spec.id}.persona')[0]['version']
        else:
            version,ok=QInputDialog.getText(dlg,'Versão do plugin','Versão (X.Y.Z):',text=version)
            if not ok:return
        name,_=QFileDialog.getSaveFileName(dlg,'Exportar persona',spec.id+'.persona','Persona (*.persona)',options=QFileDialog.Option.DontConfirmOverwrite)
        if not name:return
        path=Path(name);path=path if path.suffix=='.persona' else path.with_suffix('.persona')
        portrait=None;src=find_persona_image(spec)
        if src:
            reader=QImageReader(str(src));reader.setAutoTransform(True);size=reader.size()
            if not size.isValid():raise ValueError('Retrato inválido.')
            if size.width()>1024 or size.height()>1024:size.scale(1024,1024,Qt.AspectRatioMode.KeepAspectRatio);reader.setScaledSize(size)
            img=reader.read()
            if img.isNull():raise ValueError('Falha ao decodificar retrato.')
            buf=QBuffer();buf.open(QIODevice.OpenModeFlag.WriteOnly)
            if not img.save(buf,'PNG'):raise ValueError('Falha ao codificar retrato.')
            portrait=bytes(buf.data())
        plugins.export(path,spec,version,portrait);QMessageBox.information(dlg,'Exportação','Plugin exportado: '+str(path))
    def change_archive(value):
        nonlocal changed
        sid=selected()
        if sid is None:return
        plugins.set_archived(sid,value,[s.id for s in shell.registry.all_taxa()]);changed=True;refresh()
    search.textChanged.connect(guard(refresh));tree.currentItemChanged.connect(guard(sync))
    buttons['import'].clicked.connect(guard(do_import));buttons['export'].clicked.connect(guard(do_export));buttons['archive'].clicked.connect(guard(lambda:change_archive(True)));buttons['restore'].clicked.connect(guard(lambda:change_archive(False)));buttons['close'].clicked.connect(dlg.accept)
    try:refresh();dlg.exec()
    except Exception as exc:QMessageBox.warning(shell,'Persona Plugin Manager',str(exc))
    finally:
        if changed:shell._on_personas_changed([])
