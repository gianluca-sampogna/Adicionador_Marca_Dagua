import os
from pathlib import Path
import threading
from tkinter import filedialog, messagebox

import customtkinter as ctk

from src.core.config import WatermarkConfig, WatermarkPosition
from src.core.processor import BatchResult, process_batch, suggest_output_dir


class WatermarkApp(ctk.CTk):
    """Interface enxuta para aplicar marca d'água em lote em uma pasta de fotos."""

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.title("Aplicador de Marca d'Água")
        self.geometry("640x540")
        self.minsize(580, 500)

        self._watermark_var = ctk.StringVar()
        self._input_dir_var = ctk.StringVar()
        self._output_dir_var = ctk.StringVar()
        self._position_var = ctk.StringVar(value=WatermarkPosition.BOTTOM_RIGHT.value)
        self._scale_var = ctk.IntVar(value=20)
        self._opacity_var = ctk.IntVar(value=80)
        self._margin_var = ctk.IntVar(value=3)
        self._subfolders_var = ctk.BooleanVar(value=False)

        self._cancel_event: threading.Event | None = None
        self._worker_thread: threading.Thread | None = None
        self._last_output_dir: Path | None = None

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.grid(row=0, column=0, sticky="nsew", padx=20, pady=18)
        container.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            container,
            text="Aplicador de Marca d'Água em Lote",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        subtitle = ctk.CTkLabel(
            container,
            text="Escolha a marca d'água e a pasta de fotos para gerar uma nova pasta com o resultado.",
            text_color=("gray35", "gray70"),
        )
        subtitle.grid(row=1, column=0, sticky="w", pady=(2, 14))

        # --- Bloco 1: Arquivos e pastas ---
        paths_frame = ctk.CTkFrame(container)
        paths_frame.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        paths_frame.grid_columnconfigure(1, weight=1)

        self._watermark_entry, self._watermark_btn = self._add_path_row(
            parent=paths_frame,
            row=0,
            label="Marca d'água:",
            variable=self._watermark_var,
            placeholder="Selecione a imagem (PNG recomendado)",
            button_text="Escolher...",
            command=self._select_watermark,
        )
        self._input_entry, self._input_btn = self._add_path_row(
            parent=paths_frame,
            row=1,
            label="Pasta de fotos:",
            variable=self._input_dir_var,
            placeholder="Selecione a pasta com as fotos originais",
            button_text="Escolher...",
            command=self._select_input_dir,
        )
        self._output_entry, self._output_btn = self._add_path_row(
            parent=paths_frame,
            row=2,
            label="Pasta de destino:",
            variable=self._output_dir_var,
            placeholder="Gerada automaticamente ao escolher a origem",
            button_text="Alterar...",
            command=self._select_output_dir,
        )

        # --- Bloco 2: Configurações básicas ---
        settings_frame = ctk.CTkFrame(container)
        settings_frame.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        settings_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(settings_frame, text="Posição:").grid(
            row=0, column=0, sticky="w", padx=(14, 10), pady=(12, 8)
        )
        self._position_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=[pos.value for pos in WatermarkPosition],
            variable=self._position_var,
        )
        self._position_menu.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(0, 14), pady=(12, 8))

        self._scale_slider, self._scale_value_lbl = self._add_slider_row(
            parent=settings_frame,
            row=1,
            label="Tamanho:",
            variable=self._scale_var,
            from_=5,
            to=50,
            suffix="%",
        )
        self._opacity_slider, self._opacity_value_lbl = self._add_slider_row(
            parent=settings_frame,
            row=2,
            label="Opacidade:",
            variable=self._opacity_var,
            from_=10,
            to=100,
            suffix="%",
        )
        self._margin_slider, self._margin_value_lbl = self._add_slider_row(
            parent=settings_frame,
            row=3,
            label="Margem:",
            variable=self._margin_var,
            from_=0,
            to=15,
            suffix="%",
        )

        self._subfolders_check = ctk.CTkCheckBox(
            settings_frame,
            text="Incluir subpastas (mantém a estrutura original)",
            variable=self._subfolders_var,
        )
        self._subfolders_check.grid(
            row=4, column=0, columnspan=3, sticky="w", padx=14, pady=(6, 12)
        )

        # --- Bloco 3: Progresso e botões ---
        self._progress_bar = ctk.CTkProgressBar(container)
        self._progress_bar.grid(row=4, column=0, sticky="ew", pady=(2, 6))
        self._progress_bar.set(0)

        self._status_label = ctk.CTkLabel(
            container,
            text="Pronto para iniciar.",
            text_color=("gray30", "gray75"),
        )
        self._status_label.grid(row=5, column=0, sticky="w", pady=(0, 12))

        actions_frame = ctk.CTkFrame(container, fg_color="transparent")
        actions_frame.grid(row=6, column=0, sticky="ew")
        actions_frame.grid_columnconfigure(0, weight=1)

        self._open_output_btn = ctk.CTkButton(
            actions_frame,
            text="Abrir Pasta de Destino",
            fg_color="transparent",
            border_width=1,
            text_color=("gray15", "gray90"),
            state="disabled",
            command=self._open_output_folder,
        )
        self._open_output_btn.grid(row=0, column=0, sticky="w")

        self._cancel_btn = ctk.CTkButton(
            actions_frame,
            text="Cancelar",
            fg_color=("gray65", "gray35"),
            hover_color=("gray55", "gray28"),
            width=110,
            state="disabled",
            command=self._cancel_processing,
        )
        self._cancel_btn.grid(row=0, column=1, padx=(0, 10))

        self._start_btn = ctk.CTkButton(
            actions_frame,
            text="Aplicar Marca d'Água",
            font=ctk.CTkFont(weight="bold"),
            width=190,
            command=self._start_processing,
        )
        self._start_btn.grid(row=0, column=2, sticky="e")

        self._input_controls = [
            self._watermark_entry,
            self._watermark_btn,
            self._input_entry,
            self._input_btn,
            self._output_entry,
            self._output_btn,
            self._position_menu,
            self._scale_slider,
            self._opacity_slider,
            self._margin_slider,
            self._subfolders_check,
        ]

    def _add_path_row(
        self,
        parent: ctk.CTkFrame,
        row: int,
        label: str,
        variable: ctk.StringVar,
        placeholder: str,
        button_text: str,
        command,
    ) -> tuple[ctk.CTkEntry, ctk.CTkButton]:
        pady = (12, 6) if row == 0 else (6, 12) if row == 2 else 6
        ctk.CTkLabel(parent, text=label, width=115, anchor="w").grid(
            row=row, column=0, sticky="w", padx=(14, 8), pady=pady
        )
        entry = ctk.CTkEntry(parent, textvariable=variable, placeholder_text=placeholder)
        entry.grid(row=row, column=1, sticky="ew", padx=(0, 8), pady=pady)
        button = ctk.CTkButton(parent, text=button_text, width=96, command=command)
        button.grid(row=row, column=2, padx=(0, 14), pady=pady)
        return entry, button

    def _add_slider_row(
        self,
        parent: ctk.CTkFrame,
        row: int,
        label: str,
        variable: ctk.IntVar,
        from_: int,
        to: int,
        suffix: str,
    ) -> tuple[ctk.CTkSlider, ctk.CTkLabel]:
        ctk.CTkLabel(parent, text=label).grid(
            row=row, column=0, sticky="w", padx=(14, 10), pady=6
        )
        value_label = ctk.CTkLabel(parent, text=f"{variable.get()}{suffix}", width=48, anchor="e")
        value_label.grid(row=row, column=2, sticky="e", padx=(8, 14), pady=6)

        def _on_change(value: float) -> None:
            int_val = int(round(value))
            variable.set(int_val)
            value_label.configure(text=f"{int_val}{suffix}")

        slider = ctk.CTkSlider(
            parent,
            from_=from_,
            to=to,
            number_of_steps=to - from_,
            command=_on_change,
        )
        slider.set(variable.get())
        slider.grid(row=row, column=1, sticky="ew", pady=6)
        return slider, value_label

    def _select_watermark(self) -> None:
        selected = filedialog.askopenfilename(
            title="Selecione a imagem de marca d'água",
            filetypes=[
                ("Imagens", "*.png *.webp *.jpg *.jpeg *.bmp"),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if selected:
            self._watermark_var.set(selected)

    def _select_input_dir(self) -> None:
        selected = filedialog.askdirectory(title="Selecione a pasta com as fotos")
        if selected:
            self._input_dir_var.set(selected)
            suggested = suggest_output_dir(Path(selected))
            self._output_dir_var.set(str(suggested))

    def _select_output_dir(self) -> None:
        selected = filedialog.askdirectory(title="Selecione a pasta de destino")
        if selected:
            self._output_dir_var.set(selected)

    def _set_running_state(self, running: bool) -> None:
        state = "disabled" if running else "normal"
        for widget in self._input_controls:
            widget.configure(state=state)
        self._start_btn.configure(state=state)
        self._cancel_btn.configure(state="normal" if running else "disabled")
        if running:
            self._open_output_btn.configure(state="disabled")

    def _build_config(self) -> WatermarkConfig:
        position = WatermarkPosition(self._position_var.get())
        return WatermarkConfig(
            position=position,
            scale_percent=float(self._scale_var.get()),
            opacity_percent=float(self._opacity_var.get()),
            margin_percent=float(self._margin_var.get()),
            include_subfolders=self._subfolders_var.get(),
        )

    def _start_processing(self) -> None:
        watermark_str = self._watermark_var.get().strip()
        input_str = self._input_dir_var.get().strip()
        output_str = self._output_dir_var.get().strip()

        if not watermark_str or not input_str:
            messagebox.showwarning(
                "Campos obrigatórios",
                "Selecione a imagem da marca d'água e a pasta de fotos.",
            )
            return

        watermark_path = Path(watermark_str)
        input_dir = Path(input_str)
        output_dir = Path(output_str) if output_str else suggest_output_dir(input_dir)
        self._output_dir_var.set(str(output_dir))

        try:
            config = self._build_config()
        except ValueError as exc:
            messagebox.showerror("Configuração inválida", str(exc))
            return

        self._cancel_event = threading.Event()
        self._progress_bar.set(0)
        self._status_label.configure(text="Iniciando processamento...")
        self._set_running_state(True)

        self._worker_thread = threading.Thread(
            target=self._run_worker,
            args=(watermark_path, input_dir, output_dir, config, self._cancel_event),
            daemon=True,
        )
        self._worker_thread.start()

    def _run_worker(
        self,
        watermark_path: Path,
        input_dir: Path,
        output_dir: Path,
        config: WatermarkConfig,
        cancel_event: threading.Event,
    ) -> None:
        def _on_progress(completed: int, total: int, current_file: Path) -> None:
            self.after(0, self._update_progress, completed, total, current_file)

        try:
            result = process_batch(
                watermark_path=watermark_path,
                input_dir=input_dir,
                output_dir=output_dir,
                config=config,
                progress_callback=_on_progress,
                cancel_event=cancel_event,
            )
        except Exception as exc:
            self.after(0, self._on_worker_error, str(exc))
            return

        self.after(0, self._on_worker_finished, result)

    def _update_progress(self, completed: int, total: int, current_file: Path) -> None:
        ratio = completed / total if total > 0 else 0.0
        self._progress_bar.set(ratio)
        self._status_label.configure(
            text=f"Processando {completed} / {total}: {current_file.name}"
        )

    def _on_worker_error(self, error_message: str) -> None:
        self._set_running_state(False)
        self._progress_bar.set(0)
        self._status_label.configure(text="Erro ao iniciar o processamento.")
        messagebox.showerror("Erro", error_message)

    def _on_worker_finished(self, result: BatchResult) -> None:
        self._set_running_state(False)

        if result.total == 0:
            self._progress_bar.set(0)
            self._status_label.configure(text="Nenhuma imagem suportada foi encontrada na pasta.")
            messagebox.showinfo(
                "Sem imagens",
                "Nenhuma imagem suportada (.jpg, .jpeg, .png, .webp, .bmp) foi encontrada na pasta selecionada.",
            )
            return

        if result.output_dir.exists():
            self._last_output_dir = result.output_dir
            self._open_output_btn.configure(state="normal")

        if result.cancelled:
            self._status_label.configure(
                text=f"Cancelado. {result.processed} de {result.total} foto(s) processada(s)."
            )
            return

        self._progress_bar.set(1.0)
        if result.errors:
            self._status_label.configure(
                text=f"Concluído com avisos: {result.processed} sucesso(s), {len(result.errors)} erro(s)."
            )
            failed_preview = "\n".join(
                f"- {err.file_path.name}: {err.error}" for err in result.errors[:5]
            )
            if len(result.errors) > 5:
                failed_preview += f"\n... e mais {len(result.errors) - 5} arquivo(s)."
            messagebox.showwarning(
                "Concluído com erros",
                f"{result.processed} foto(s) salva(s) em:\n{result.output_dir}\n\n"
                f"Falha em {len(result.errors)} arquivo(s):\n{failed_preview}",
            )
        else:
            self._status_label.configure(
                text=f"Concluído! {result.processed} foto(s) salva(s) em {result.output_dir.name}."
            )
            messagebox.showinfo(
                "Concluído",
                f"{result.processed} foto(s) processada(s) com sucesso!\n\n"
                f"Pasta de destino:\n{result.output_dir}",
            )

    def _cancel_processing(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
            self._status_label.configure(text="Cancelando processamento...")
            self._cancel_btn.configure(state="disabled")

    def _open_output_folder(self) -> None:
        if self._last_output_dir and self._last_output_dir.exists():
            os.startfile(self._last_output_dir)

    def _on_close(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
        self.destroy()
