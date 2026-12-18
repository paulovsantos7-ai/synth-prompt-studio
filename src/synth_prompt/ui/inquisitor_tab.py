"""UI PyQt6 do módulo especial 'O Grande Inquisidor' (v1.4.0) — abre em aba cheia sob demanda."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.inquisitor_engine import (
    AuditReport,
    Finding,
    InquisitorEngine,
    PROFILES,
    SEVERITY_ORDER,
    audit_payload,
    export_markdown,
    resolve_default_project_root,
    save_baseline,
    write_report_file,
)


class _SeverityItem(QTableWidgetItem):
    """Ordenação real por severidade crítica (CRITICAL < HIGH < MEDIUM < LOW < INFO)."""

    def __lt__(self, other: QTableWidgetItem) -> bool:
        a = SEVERITY_ORDER.get(self.text(), 99)
        b = SEVERITY_ORDER.get(other.text(), 99)
        return a < b


class _AuditWorker(QThread):
    finished_report = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, root: Path, profile: str, baseline_path: Path | None = None) -> None:
        super().__init__()
        self._root = root
        self._profile = profile
        self._baseline = baseline_path

    def run(self) -> None:
        try:
            rep = InquisitorEngine(root=self._root, profile=self._profile, baseline_path=self._baseline).run()
            self.finished_report.emit(rep)
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class InquisitorTab(QWidget):
    """Aba cheia Zero-Trust: Auditoria Total, Interop/SBOM, Scanner de Prompt e Relatórios."""

    def __init__(
        self,
        *,
        project_root: Path | None = None,
        lua_bridge: Any = None,
        on_inject_prompt: Callable[[str], None] | None = None,
        get_stage_prompt: Callable[[], str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._root = project_root or resolve_default_project_root()
        self._lua = lua_bridge
        self._on_inject_prompt = on_inject_prompt
        self._get_stage_prompt = get_stage_prompt
        self._tokens: dict[str, Any] = {}
        self._report: AuditReport | None = None
        self._filtered_findings: list[Finding] = []
        self._worker: _AuditWorker | None = None
        self._baseline_path = Path.home() / ".config" / "synth-prompt" / "inquisitor_baseline.json"
        self._pillar_bars: dict[str, QProgressBar] = {}

        root_l = QVBoxLayout(self)
        root_l.setContentsMargins(8, 8, 8, 8)
        root_l.setSpacing(8)

        # --- Header do Tribunal Zero-Trust ---
        hdr = QFrame()
        hdr.setObjectName("motorCard")
        hh = QHBoxLayout(hdr)
        hh.setContentsMargins(10, 8, 10, 8)
        hh.setSpacing(8)

        title_lbl = QLabel("⚖️ O GRANDE INQUISIDOR")
        title_lbl.setObjectName("launcherAccent")
        hh.addWidget(title_lbl)

        self.verdict_badge = QLabel("● AGUARDANDO")
        self.verdict_badge.setStyleSheet("padding: 3px 10px; border: 1px solid #64748b; border-radius: 6px; font-weight: 900;")
        hh.addWidget(self.verdict_badge)

        hh.addWidget(QLabel("Perfil:"))
        self.profile_combo = QComboBox()
        for prof in PROFILES:
            self.profile_combo.addItem(prof, prof)
        self.profile_combo.setCurrentText("PARANOICO")
        hh.addWidget(self.profile_combo)

        self.root_edit = QLineEdit(str(self._root))
        self.root_edit.setMinimumWidth(220)
        self.root_edit.setToolTip("Diretório raiz a auditar")
        hh.addWidget(self.root_edit, 1)

        btn_pick = QPushButton("📁 Alvo")
        btn_pick.clicked.connect(self._pick_root)
        hh.addWidget(btn_pick)

        self.btn_run = QPushButton("⚡ Auditar Agora")
        self.btn_run.setToolTip("Executar auditoria Zero-Trust completa em thread separada")
        self.btn_run.clicked.connect(self.run_audit)
        hh.addWidget(self.btn_run)
        root_l.addWidget(hdr)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(6)
        self.progress.setVisible(False)
        root_l.addWidget(self.progress)

        # --- Faixa dos 5 Pilares ---
        pillars_frame = QFrame()
        pillars_frame.setObjectName("motorCard")
        ph = QHBoxLayout(pillars_frame)
        ph.setContentsMargins(10, 6, 10, 6)
        ph.setSpacing(10)
        for pid, pname in (
            ("SEC", "SEC Segurança"),
            ("CON", "CON Consistência"),
            ("INT", "INT Interop"),
            ("ZTR", "ZTR Zero-Trust"),
            ("REL", "REL Governança"),
        ):
            box = QVBoxLayout()
            box.setSpacing(2)
            lbl = QLabel(pname)
            lbl.setObjectName("launcherMuted")
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setFixedHeight(14)
            bar.setFormat("%v/100")
            self._pillar_bars[pid] = bar
            box.addWidget(lbl)
            box.addWidget(bar)
            ph.addLayout(box, 1)
        root_l.addWidget(pillars_frame)

        # --- Sub-abas Internas ---
        self.sub = QTabWidget()

        # Sub-aba 1: Achados
        tab_find = QWidget()
        fv = QVBoxLayout(tab_find)
        fbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filtrar por regra, arquivo, CWE ou título...")
        self.search_edit.textChanged.connect(self._refresh_findings_table)
        self.sev_combo = QComboBox()
        self.sev_combo.addItems(["TODAS", "CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"])
        self.sev_combo.currentTextChanged.connect(self._refresh_findings_table)
        self.pil_combo = QComboBox()
        self.pil_combo.addItems(["TODOS", "SEC", "CON", "INT", "ZTR", "REL"])
        self.pil_combo.currentTextChanged.connect(self._refresh_findings_table)
        self.count_lbl = QLabel("0 achados")
        self.count_lbl.setObjectName("launcherMuted")
        fbar.addWidget(self.search_edit, 1)
        fbar.addWidget(QLabel("Sev:"))
        fbar.addWidget(self.sev_combo)
        fbar.addWidget(QLabel("Pilar:"))
        fbar.addWidget(self.pil_combo)
        fbar.addWidget(self.count_lbl)
        fv.addLayout(fbar)

        split = QSplitter(Qt.Orientation.Vertical)
        self.findings_table = QTableWidget(0, 6)
        self.findings_table.setHorizontalHeaderLabels(["Sev", "Pilar", "Regra", "CWE", "Local", "Título"])
        self.findings_table.setSortingEnabled(True)
        self.findings_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.findings_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        hhdr = self.findings_table.horizontalHeader()
        hhdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        hhdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.findings_table.itemSelectionChanged.connect(self._show_selected_finding)
        split.addWidget(self.findings_table)

        self.detail_edit = QPlainTextEdit()
        self.detail_edit.setReadOnly(True)
        self.detail_edit.setPlaceholderText("Selecione um achado acima para inspecionar evidência sanitizada e remediação.")
        split.addWidget(self.detail_edit)
        split.setSizes([340, 140])
        fv.addWidget(split, 1)
        self.sub.addTab(tab_find, "🔍 Achados")

        # Sub-aba 2: Interop & SBOM
        tab_interop = QWidget()
        iv = QVBoxLayout(tab_interop)
        self.env_lbl = QLabel("Runtime: execute a auditoria para inspecionar Python, Lua/lupa e PyQt6.")
        self.env_lbl.setWordWrap(True)
        self.env_lbl.setObjectName("launcherMuted")
        iv.addWidget(self.env_lbl)

        isplit = QSplitter(Qt.Orientation.Vertical)
        self.interop_table = QTableWidget(0, 5)
        self.interop_table.setHorizontalHeaderLabels(["Tipo", "Origem", "Alvo", "Status", "Detalhe"])
        self.interop_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.interop_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        isplit.addWidget(self.interop_table)

        self.sbom_table = QTableWidget(0, 3)
        self.sbom_table.setHorizontalHeaderLabels(["Pacote", "Especificação", "Pin Exato (==)"])
        self.sbom_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sbom_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        isplit.addWidget(self.sbom_table)
        isplit.setSizes([280, 160])
        iv.addWidget(isplit, 1)
        self.sub.addTab(tab_interop, "🔗 Interop / SBOM")

        # Sub-aba 3: Scanner de Prompt / Payload Zero-Trust
        tab_pay = QWidget()
        pv = QVBoxLayout(tab_pay)
        pbar = QHBoxLayout()
        btn_pull = QPushButton("📥 Puxar do Palco")
        btn_pull.clicked.connect(self._pull_stage_prompt)
        btn_paste = QPushButton("📋 Colar")
        btn_paste.clicked.connect(self._paste_payload)
        btn_scan_pay = QPushButton("⚡ Auditar Payload")
        btn_scan_pay.clicked.connect(self._scan_payload_now)
        btn_clr_pay = QPushButton("🧹 Limpar")
        btn_clr_pay.clicked.connect(lambda: (self.payload_edit.clear(), self.payload_table.setRowCount(0), self.payload_verdict.setText("Aguardando payload")))
        self.payload_verdict = QLabel("Aguardando payload")
        self.payload_verdict.setObjectName("launcherAccent")
        pbar.addWidget(btn_pull)
        pbar.addWidget(btn_paste)
        pbar.addWidget(btn_scan_pay)
        pbar.addWidget(btn_clr_pay)
        pbar.addStretch(1)
        pbar.addWidget(self.payload_verdict)
        pv.addLayout(pbar)

        psplit = QSplitter(Qt.Orientation.Vertical)
        self.payload_edit = QPlainTextEdit()
        self.payload_edit.setPlaceholderText("Cole um prompt, JSON ou log aqui para checar Prompt Injection, Unicode Trojan Source, segredos, CPF real, IPs internos e tags XML desbalanceadas.")
        psplit.addWidget(self.payload_edit)
        self.payload_table = QTableWidget(0, 4)
        self.payload_table.setHorizontalHeaderLabels(["Sev", "Linha", "Regra", "Título / Evidência Sanitizada"])
        self.payload_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.payload_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        psplit.addWidget(self.payload_table)
        psplit.setSizes([240, 200])
        pv.addWidget(psplit, 1)
        self.sub.addTab(tab_pay, "🧪 Scanner Payload")

        # Sub-aba 4: Relatórios, Baseline & Métricas
        tab_rep = QWidget()
        rv = QVBoxLayout(tab_rep)
        rbar = QHBoxLayout()
        btn_seal = QPushButton("🔐 Selar Baseline SHA-256")
        btn_seal.clicked.connect(self._seal_baseline)
        btn_json = QPushButton("Export JSON")
        btn_json.clicked.connect(lambda: self._export_file("JSON", "inquisitor_report.json", "JSON (*.json)"))
        btn_md = QPushButton("Export MD")
        btn_md.clicked.connect(lambda: self._export_file("MD", "inquisitor_report.md", "Markdown (*.md)"))
        btn_sarif = QPushButton("Export SARIF")
        btn_sarif.clicked.connect(lambda: self._export_file("SARIF", "inquisitor_report.sarif.json", "SARIF (*.sarif.json *.json)"))
        btn_html = QPushButton("Export HTML")
        btn_html.clicked.connect(lambda: self._export_file("HTML", "inquisitor_report.html", "HTML (*.html)"))
        btn_inj = QPushButton("📤 Injetar no Palco")
        btn_inj.setToolTip("Envia o parecer Markdown ao Palco para correção assistida")
        btn_inj.clicked.connect(self._inject_to_stage)
        rbar.addWidget(btn_seal)
        rbar.addWidget(btn_json)
        rbar.addWidget(btn_md)
        rbar.addWidget(btn_sarif)
        rbar.addWidget(btn_html)
        rbar.addStretch(1)
        rbar.addWidget(btn_inj)
        rv.addLayout(rbar)

        self.summary_lbl = QLabel("Execute a auditoria para gerar métricas, digest SHA-256 e diff de baseline.")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setObjectName("launcherMuted")
        rv.addWidget(self.summary_lbl)

        self.report_preview = QPlainTextEdit()
        self.report_preview.setReadOnly(True)
        rv.addWidget(self.report_preview, 1)
        self.sub.addTab(tab_rep, "📊 Relatórios / Métricas")

        root_l.addWidget(self.sub, 1)

    def _pick_root(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Selecionar Diretório Alvo", self.root_edit.text())
        if chosen:
            self.root_edit.setText(chosen)
            self._root = Path(chosen)

    def run_audit(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        target = Path(self.root_edit.text().strip() or str(self._root))
        # SYNTH_CARD_GRID_QA_V1
        profile = str(self.profile_combo.currentData() or "PARANOICO")
        if not target.is_dir():
            QMessageBox.warning(self, "O Grande Inquisidor", "Selecione um diretório válido.")
            return
        print(f"[INQUISITOR] audit started profile={profile}", flush=True)
        self.btn_run.setEnabled(False)
        self.progress.setVisible(True)
        self.verdict_badge.setText("● AUDITANDO…")
        self._worker = _AuditWorker(target, profile, self._baseline_path)
        self._worker.finished_report.connect(self._on_audit_done)
        self._worker.failed.connect(self._on_audit_failed)
        self._worker.start()

    def _on_audit_failed(self, err: str) -> None:
        print("[INQUISITOR] audit failed; see error dialog", flush=True)
        self.btn_run.setEnabled(True)
        self.progress.setVisible(False)
        self.verdict_badge.setText("● ERRO")
        QMessageBox.critical(self, "O Grande Inquisidor — Falha", err)

    def _on_audit_done(self, report: AuditReport) -> None:
        self.btn_run.setEnabled(True)
        self.progress.setVisible(False)
        self._report = report
        m = report.metrics
        print(f"[INQUISITOR] audit completed files={m['files_audited']} findings={m['findings_total']} verdict={m['verdict']} duration_ms={m['duration_ms']}", flush=True)
        self._apply_verdict_style(m["verdict"], m["score"], m["rank"])

        for pid, bar in self._pillar_bars.items():
            bar.setValue(int(m["pillar_scores"].get(pid, 0)))

        self._refresh_findings_table()

        env = report.runtime_env
        self.env_lbl.setText(
            f"Python: {env.get('python_version')} ({'venv' if env.get('in_venv') else 'SISTEMA!'})  |  "
            f"Lua: {env.get('lua_version')}  |  lupa submods: {env.get('lupa_submodules')}  |  "
            f"PyQt6: {'OK' if env.get('pyqt6_installed') else 'AUSENTE'}  |  Interop OK: {m['interop_ok_pct']}%"
        )

        self.interop_table.setRowCount(len(report.interop))
        for r, item in enumerate(report.interop):
            self.interop_table.setItem(r, 0, QTableWidgetItem(item.kind))
            self.interop_table.setItem(r, 1, QTableWidgetItem(item.source))
            self.interop_table.setItem(r, 2, QTableWidgetItem(item.target))
            self.interop_table.setItem(r, 3, QTableWidgetItem(item.status))
            self.interop_table.setItem(r, 4, QTableWidgetItem(item.detail))

        self.sbom_table.setRowCount(len(report.sbom))
        for r, sb in enumerate(report.sbom):
            self.sbom_table.setItem(r, 0, QTableWidgetItem(sb["package"]))
            self.sbom_table.setItem(r, 1, QTableWidgetItem(sb["version_spec"]))
            self.sbom_table.setItem(r, 2, QTableWidgetItem("SIM" if sb["pinned_exact"] else "NÃO"))

        bd = report.baseline_diff
        sc = m["severity_counts"]
        self.summary_lbl.setText(
            f"Veredito: {m['verdict']} ({m['score']}/100 · {m['rank']})  |  "
            f"C={sc['CRITICAL']} H={sc['HIGH']} M={sc['MEDIUM']} L={sc['LOW']} I={sc['INFO']}  |  "
            f"Arquivos: {m['files_audited']} ({m['loc_total']} LOC · {m['findings_per_kloc']}/KLOC)  |  "
            f"Tempo: {m['duration_ms']} ms  |  Baseline: {bd.get('status')} "
            f"(+{len(bd.get('added', []))} ~{len(bd.get('modified', []))} -{len(bd.get('deleted', []))})  |  "
            f"SHA-256: {report.self_digest_sha256[:20]}…"
        )
        self.report_preview.setPlainText(export_markdown(report))
        self.sub.setTabText(0, f"🔍 Achados ({len(report.findings)})")

    def _apply_verdict_style(self, verdict: str, score: int, rank: str) -> None:
        cmap = {
            "APROVADO": self._tokens.get("good", "#10B981"),
            "CONDICIONAL": self._tokens.get("warn", "#F59E0B"),
            "QUARENTENA": "#F97316",
            "VETADO": self._tokens.get("danger", "#EF4444"),
        }
        col = str(cmap.get(verdict, "#94A3B8"))
        bg = str(self._tokens.get("bg_deep", "#040B1A"))
        self.verdict_badge.setText(f"● {verdict} · {score}/100 ({rank})")
        self.verdict_badge.setStyleSheet(
            f"color: {col}; background: {bg}; border: 1px solid {col}; "
            f"border-radius: 6px; padding: 3px 10px; font-weight: 900;"
        )

    def _refresh_findings_table(self) -> None:
        if not self._report:
            return
        q = self.search_edit.text().strip().lower()
        sev_f = self.sev_combo.currentText()
        pil_f = self.pil_combo.currentText()
        rows: list[Finding] = []
        for f in self._report.findings:
            if sev_f != "TODAS" and f.severity != sev_f:
                continue
            if pil_f != "TODOS" and f.pillar != pil_f:
                continue
            if q and q not in f"{f.rule_id} {f.file} {f.cwe} {f.title} {f.detail}".lower():
                continue
            rows.append(f)
        self._filtered_findings = rows
        self.count_lbl.setText(f"{len(rows)}/{len(self._report.findings)} achados")

        self.findings_table.setSortingEnabled(False)
        self.findings_table.setRowCount(len(rows))
        for r, f in enumerate(rows):
            s_item = _SeverityItem(f.severity)
            s_item.setData(Qt.ItemDataRole.UserRole, r)
            self.findings_table.setItem(r, 0, s_item)
            self.findings_table.setItem(r, 1, QTableWidgetItem(f.pillar))
            self.findings_table.setItem(r, 2, QTableWidgetItem(f.rule_id))
            self.findings_table.setItem(r, 3, QTableWidgetItem(f.cwe or "-"))
            self.findings_table.setItem(r, 4, QTableWidgetItem(f"{f.file}:{f.line}" if f.file else "-"))
            self.findings_table.setItem(r, 5, QTableWidgetItem(f.title))
        self.findings_table.setSortingEnabled(True)

    def _show_selected_finding(self) -> None:
        sel = self.findings_table.selectedItems()
        if not sel:
            return
        row = sel[0].row()
        it0 = self.findings_table.item(row, 0)
        idx = it0.data(Qt.ItemDataRole.UserRole) if it0 is not None else row
        if not isinstance(idx, int) or not (0 <= idx < len(self._filtered_findings)):
            return
        f = self._filtered_findings[idx]
        self.detail_edit.setPlainText(
            f"[{f.id}] {f.severity} · {f.pillar} · {f.rule_id} ({f.cwe or 'N/A'}) · Confiança: {f.confidence}\n"
            f"Local: {f.file or '-'}:{f.line}:{f.col}\n"
            f"Título: {f.title}\n"
            f"Detalhe: {f.detail}\n"
            f"Evidência (sanitizada): {f.evidence or '(nenhuma)'}\n"
            f"Remediação: {f.remediation or '(avaliar manualmente)'}"
        )

    def _pull_stage_prompt(self) -> None:
        if self._get_stage_prompt:
            txt = self._get_stage_prompt()
            if txt.strip():
                self.payload_edit.setPlainText(txt)
                self._scan_payload_now()
                return
        QMessageBox.information(self, "Scanner Payload", "Nenhum prompt disponível no Palco.")

    def _paste_payload(self) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            self.payload_edit.setPlainText(cb.text())
            self._scan_payload_now()

    def _scan_payload_now(self) -> None:
        prof = str(self.profile_combo.currentData() or "PARANOICO")
        rep = audit_payload(self.payload_edit.toPlainText(), profile=prof)
        m = rep.metrics
        self.payload_verdict.setText(f"{m['verdict']} · {m['score']}/100 · {len(rep.findings)} achados")
        self.payload_table.setRowCount(len(rep.findings))
        for r, f in enumerate(rep.findings):
            self.payload_table.setItem(r, 0, _SeverityItem(f.severity))
            self.payload_table.setItem(r, 1, QTableWidgetItem(str(f.line)))
            self.payload_table.setItem(r, 2, QTableWidgetItem(f.rule_id))
            self.payload_table.setItem(r, 3, QTableWidgetItem(f"{f.title} | {f.evidence}"))

    def _seal_baseline(self) -> None:
        if not self._report:
            QMessageBox.information(self, "Baseline SHA-256", "Execute uma auditoria antes de selar o baseline.")
            return
        save_baseline(self._report, self._baseline_path)
        QMessageBox.information(
            self, "Baseline Selado",
            f"Selo SHA-256 gravado com {len(self._report.file_hashes)} arquivos em:\n{self._baseline_path}",
        )

    def _export_file(self, fmt: str, default_name: str, filt: str) -> None:
        if not self._report:
            QMessageBox.information(self, "Exportar Relatório", "Execute uma auditoria primeiro.")
            return
        dest, _ = QFileDialog.getSaveFileName(self, f"Salvar Relatório {fmt}", str(Path.home() / default_name), filt)
        if not dest:
            return
        write_report_file(self._report, Path(dest), fmt)
        QMessageBox.information(self, "Relatório Salvo", f"Arquivo {fmt} gravado com permissão 0600 em:\n{dest}")

    def _inject_to_stage(self) -> None:
        if not self._report:
            QMessageBox.information(self, "Injetar no Palco", "Execute uma auditoria primeiro.")
            return
        md = export_markdown(self._report, max_findings=40)
        if self._on_inject_prompt:
            self._on_inject_prompt(md)
        else:
            cb = QApplication.clipboard()
            if cb is not None:
                cb.setText(md)
            QMessageBox.information(self, "Copiado", "Parecer Markdown copiado para a área de transferência.")

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens)
        if self._report:
            m = self._report.metrics
            self._apply_verdict_style(m["verdict"], m["score"], m["rank"])

    def closeEvent(self, e) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(1500)
        super().closeEvent(e)
