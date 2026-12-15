"""Windows desktop prototype for manual wall calibration and path preview."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from capture_windows import CapturedFrame, WindowInfo, capture_window, list_visible_windows
from trajectory import Bounds, Point, trace_reflections
from vision import (
    GuideEndpoints,
    RankCenter,
    detect_guide_endpoints,
    detect_rank_centers,
    detect_stage_bounds,
    fit_stage_bounds,
    guide_direction_from_origin,
    match_rank_to_guide_axis,
)

APP_TITLE = "壁反射ルート予想 - 試作"
CAPTURE_INTERVAL_MS = 700


class PredictorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("700x1050")
        self.root.minsize(560, 720)

        self.windows: list[WindowInfo] = []
        self.frame: CapturedFrame | None = None
        self.frame_image: Image.Image | None = None
        self.preview_scale = 1.0
        self.board: Bounds | None = None
        self.blocks: list[Bounds] = []
        self.origin: Point | None = None
        self.direction: Point | None = None
        self.rank_centers: dict[str, RankCenter] = {}
        self.guide_endpoints: GuideEndpoints | None = None
        self.selected_rank: str | None = None
        self.guide_tracking = False
        self.guide_origin_error = ""
        self.preview_offset = (0.0, 0.0)
        self.mode: str | None = None
        self.drag_start: Point | None = None
        self.running = False
        self.last_capture_error = ""
        self.route_error = ""
        self.capture_photo: ImageTk.PhotoImage | None = None

        self.window_choice = tk.StringVar()
        self.status = tk.StringVar(value="ウィンドウを選んで「取得開始」を押してください。")
        self.mode_text = tk.StringVar(value="操作: 待機中")
        self.bounce_count = tk.IntVar(value=5)
        self.zoom_percent = tk.DoubleVar(value=100)

        self._build_ui()
        self.refresh_windows()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self.root, padding=(10, 8))
        toolbar.pack(fill="x")
        window_row = ttk.Frame(toolbar)
        window_row.pack(fill="x")
        ttk.Label(window_row, text="取り込みウィンドウ:").pack(side="left")
        self.window_box = ttk.Combobox(
            window_row, textvariable=self.window_choice, state="readonly", width=28
        )
        self.window_box.pack(side="left", fill="x", expand=True, padx=(6, 8))
        ttk.Button(window_row, text="一覧更新", command=self.refresh_windows).pack(
            side="left"
        )
        self.capture_button = ttk.Button(
            window_row, text="取得開始", command=self.toggle_capture
        )
        self.capture_button.pack(side="left", padx=(8, 0))
        ttk.Label(
            toolbar,
            textvariable=self.status,
            anchor="w",
            justify="left",
            wraplength=660,
        ).pack(fill="x", padx=(2, 0), pady=(5, 0))

        controls = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        controls.pack(fill="x")
        action_row = ttk.Frame(controls)
        action_row.pack(fill="x")
        for column in range(4):
            action_row.columnconfigure(column, weight=1, uniform="action")
        ttk.Button(
            action_row, text="壁の範囲を指定", command=lambda: self.set_mode("board")
        ).grid(row=0, column=0, sticky="ew", padx=2, pady=2)
        ttk.Button(
            action_row, text="ステージを自動検出", command=self.auto_detect_stage
        ).grid(row=0, column=1, sticky="ew", padx=2, pady=2)
        ttk.Button(
            action_row,
            text="発射位置を指定",
            command=lambda: self.set_mode("origin"),
        ).grid(row=0, column=2, sticky="ew", padx=2, pady=2)
        ttk.Button(
            action_row,
            text="候補から発射位置を指定",
            command=self.auto_detect_rank_centers,
        ).grid(row=0, column=3, sticky="ew", padx=2, pady=2)

        guide_row = ttk.Frame(controls)
        guide_row.pack(fill="x", pady=(2, 0))
        self.guide_button = ttk.Button(
            guide_row,
            text="実際の矢印から反射ルートを予測",
            command=self.detect_actual_guide,
        )
        self.guide_button.pack(fill="x", padx=2)

        block_row = ttk.Frame(controls)
        block_row.pack(fill="x", pady=(2, 0))
        for column in range(3):
            block_row.columnconfigure(column, weight=1, uniform="block")
        ttk.Button(
            block_row,
            text="反射ブロックを配置",
            command=lambda: self.set_mode("block"),
        ).grid(row=0, column=0, sticky="ew", padx=2)
        ttk.Button(
            block_row,
            text="ブロックを削除",
            command=lambda: self.set_mode("block-delete"),
        ).grid(row=0, column=1, sticky="ew", padx=2)
        ttk.Button(
            block_row,
            text="ブロック全消去",
            command=self.clear_reflection_blocks,
        ).grid(row=0, column=2, sticky="ew", padx=2)

        option_row = ttk.Frame(controls)
        option_row.pack(fill="x", pady=(2, 0))
        for column in range(3):
            option_row.columnconfigure(column, weight=1, uniform="option")
        ttk.Button(
            option_row,
            text="進行方向を指定",
            command=lambda: self.set_mode("direction"),
        ).grid(row=0, column=0, sticky="ew", padx=2)
        bounce_controls = ttk.Frame(option_row)
        bounce_controls.grid(row=0, column=1)
        ttk.Label(bounce_controls, text="反射回数:").pack(side="left", padx=(2, 4))
        self.bounce_box = ttk.Spinbox(
            bounce_controls,
            from_=1,
            to=30,
            width=5,
            textvariable=self.bounce_count,
            command=self.redraw_source,
        )
        self.bounce_box.pack(side="left")
        self.bounce_box.bind("<KeyRelease>", lambda _event: self.redraw_source())
        ttk.Button(
            option_row, text="設定をクリア", command=self.clear_calibration
        ).grid(row=0, column=2, sticky="ew", padx=2)

        settings = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        settings.pack(fill="x")
        ttk.Label(settings, text="映像倍率:").pack(side="left", padx=(2, 4))
        self.zoom_label = ttk.Label(settings, text="100%")
        self.zoom_label.pack(side="left")
        ttk.Scale(
            settings,
            from_=40,
            to=200,
            variable=self.zoom_percent,
            command=self.on_zoom_change,
            length=120,
        ).pack(side="left", padx=(4, 8))
        ttk.Label(
            settings,
            textvariable=self.mode_text,
            anchor="w",
            justify="left",
            wraplength=400,
        ).pack(side="left", fill="x", expand=True, padx=(8, 0))

        source_panel = ttk.LabelFrame(
            self.root,
            text="ミラー映像と反射ルート（縦表示）",
            padding=6,
        )
        source_panel.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        source_view = ttk.Frame(source_panel)
        source_view.pack(fill="both", expand=True)
        source_view.rowconfigure(0, weight=1)
        source_view.columnconfigure(0, weight=1)
        self.source_canvas = tk.Canvas(
            source_view,
            background="#171a20",
            highlightthickness=0,
            width=600,
            height=720,
        )
        source_hbar = ttk.Scrollbar(
            source_view, orient="horizontal", command=self.source_canvas.xview
        )
        source_vbar = ttk.Scrollbar(
            source_view, orient="vertical", command=self.source_canvas.yview
        )
        self.source_canvas.configure(
            xscrollcommand=source_hbar.set, yscrollcommand=source_vbar.set
        )
        self.source_canvas.grid(row=0, column=0, sticky="nsew")
        source_vbar.grid(row=0, column=1, sticky="ns")
        source_hbar.grid(row=1, column=0, sticky="ew")
        self.source_canvas.bind("<ButtonPress-1>", self.on_source_press)
        self.source_canvas.bind("<B1-Motion>", self.on_source_motion)
        self.source_canvas.bind("<ButtonRelease-1>", self.on_source_release)
        self.source_canvas.bind("<Configure>", self.on_source_canvas_resize)
        self.root.after(200, self.redraw_source)

    def refresh_windows(self) -> None:
        try:
            self.windows = [
                window for window in list_visible_windows() if window.title != APP_TITLE
            ]
        except Exception as error:
            self.status.set(f"ウィンドウ一覧を取得できません: {error}")
            return

        self.window_box["values"] = [window.title for window in self.windows]
        if self.windows:
            selected = next(
                (window for window in self.windows if window.title == self.window_choice.get()),
                None,
            )
            if selected is None:
                selected = next(
                    (window for window in self.windows if "letsview" in window.title.casefold()),
                    None,
                )
            self.window_choice.set(selected.title if selected else "")
            self.status.set(
                "LetsViewの表示ウィンドウを確認してから取得を開始してください。"
                if selected
                else "取り込むLetsViewウィンドウを一覧から選択してください。"
            )
        else:
            self.window_choice.set("")
            self.status.set("表示中のウィンドウがありません。")

    def selected_window(self) -> WindowInfo | None:
        title = self.window_choice.get()
        return next((window for window in self.windows if window.title == title), None)

    def toggle_capture(self) -> None:
        if self.running:
            self.running = False
            self.capture_button.configure(text="取得開始")
            self.status.set("画面取得を停止しました。")
            return

        window = self.selected_window()
        if window is None:
            self.refresh_windows()
            messagebox.showwarning("ウィンドウ未選択", "取り込むウィンドウを選択してください。")
            return

        self.running = True
        self.capture_button.configure(text="取得停止")
        self.status.set("画面を取得しています。対象ウィンドウを手前に表示してください。")
        self._capture_tick()

    def _capture_tick(self) -> None:
        if not self.running:
            return

        window = self.selected_window()
        if window is None:
            self.status.set("対象ウィンドウが一覧から見つかりません。")
            self.running = False
            self.capture_button.configure(text="取得開始")
            return

        try:
            captured = capture_window(window.handle)
            dimensions_changed = (
                self.frame is not None
                and (captured.width, captured.height) != (self.frame.width, self.frame.height)
            )
            self.frame = captured
            self.frame_image = Image.frombuffer(
                "RGB",
                (captured.width, captured.height),
                captured.bgra,
                "raw",
                "BGRX",
                0,
                1,
            ).copy()
            if dimensions_changed:
                self.clear_calibration(show_status=False)
                self.status.set("画面サイズが変わったため、盤面を再設定してください。")
            else:
                self.status.set(
                    f"取得中: {captured.width} × {captured.height} px。"
                    "ウィンドウが隠れると映像も隠れます。"
                )
            self.last_capture_error = ""
            self.redraw_source()
            if self.guide_tracking:
                self._refresh_actual_guide()
        except Exception as error:
            message = str(error)
            if message != self.last_capture_error:
                self.status.set(f"画面を取得できません: {message}")
                self.last_capture_error = message

        if self.running:
            self.root.after(CAPTURE_INTERVAL_MS, self._capture_tick)

    def set_mode(self, mode: str) -> None:
        if self.frame is None:
            self.status.set("先に画面取得を開始してください。")
            return
        if self.guide_tracking:
            self._stop_guide_tracking()
        if (
            mode in ("origin", "direction", "block", "block-delete")
            and self.board is None
        ):
            self.status.set("先に盤面の範囲を指定してください。")
            return
        if mode == "direction" and self.origin is None:
            self.status.set("先に発射位置を指定してください。")
            return
        self.mode = mode
        descriptions = {
            "board": "操作: 入力画面上で盤面の内側をドラッグ",
            "origin": "操作: キャラ本体の中心をクリック",
            "direction": "操作: 赤い発射位置から進行方向へドラッグ",
            "block": "操作: 盤面内をドラッグして反射ブロックを配置",
            "block-delete": "操作: 削除する反射ブロックをクリック",
        }
        self.mode_text.set(descriptions[mode])
        if mode == "block":
            self.status.set("盤面内をドラッグして、壁として反射する矩形ブロックを配置します。")
        elif mode == "block-delete":
            self.status.set("削除するブロックをクリックしてください。")

    def clear_reflection_blocks(self) -> None:
        self.blocks.clear()
        if self.mode in ("block", "block-delete"):
            self.mode = None
            self.mode_text.set("操作: 待機中")
        self.status.set("配置した反射ブロックをすべて削除しました。")
        self.redraw_source()

    def on_zoom_change(self, value: str) -> None:
        zoom = int(round(float(value)))
        self.zoom_label.configure(text=f"{zoom}%")
        self.redraw_source()

    def clear_calibration(self, show_status: bool = True) -> None:
        self._stop_guide_tracking()
        self.board = None
        self.blocks.clear()
        self.origin = None
        self.direction = None
        self.rank_centers.clear()
        self.guide_endpoints = None
        self.selected_rank = None
        self.drag_start = None
        self.route_error = ""
        self.mode = None
        self.mode_text.set("操作: 待機中")
        if show_status:
            self.status.set("盤面・発射位置・方向の設定をクリアしました。")
        self.redraw_source()

    def auto_detect_stage(self) -> None:
        if self.frame_image is None:
            self.status.set("先に画面取得を開始してください。")
            return
        bounds = detect_stage_bounds(self.frame_image)
        if bounds is None:
            self.status.set(
                "ステージ候補を検出できません。壁の範囲をドラッグして手動指定してください。"
            )
            return

        self._stop_guide_tracking()
        self.board = bounds
        self.blocks.clear()
        self.rank_centers.clear()
        self.guide_endpoints = None
        self.selected_rank = None
        if self.origin is not None and not self._inside(self.origin, bounds):
            self.origin = None
            self.direction = None
        self.status.set(
            "色の分布から幅:高さ=8:9のステージ範囲候補を表示しました。"
            "緑枠が違う場合は壁の範囲をドラッグして修正してください。"
        )
        self.redraw_source()

    def detect_actual_guide(self) -> None:
        if self.guide_tracking:
            self._stop_guide_tracking()
            self.status.set("実際の矢印の自動認識を停止しました。")
            return
        if self.frame_image is None:
            self.status.set("先に画面取得を開始してください。")
            return
        if self.board is None:
            self.status.set("先に盤面を自動検出するか、手動で指定してください。")
            return

        self.status.set("発射キャラクター候補と実際の矢印を読み取り中です...")
        self.root.update_idletasks()
        try:
            candidates = detect_rank_centers(self.frame_image, self.board)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self.rank_centers.clear()
            self.guide_origin_error = f"順位文字のOCRに失敗しました: {error}"
        else:
            self.rank_centers = {
                candidate.rank: candidate for candidate in candidates
            }
            self.guide_origin_error = ""

        self.guide_tracking = True
        self.guide_button.configure(text="矢印の自動更新を停止")
        self.origin = None
        self.direction = None
        self.selected_rank = None
        self.mode = "guide-origin"
        self.mode_text.set("操作: 矢印を探しています")
        self._refresh_actual_guide()

    def _stop_guide_tracking(self) -> None:
        self.guide_tracking = False
        self.guide_button.configure(text="実際の矢印から反射ルートを予測")
        if self.mode == "guide-origin":
            self.mode = None
        self.mode_text.set("操作: 待機中")

    def _refresh_actual_guide(self) -> None:
        if not self.guide_tracking or self.frame_image is None or self.board is None:
            return
        try:
            endpoints = detect_guide_endpoints(self.frame_image, self.board)
        except ValueError as error:
            self.direction = None
            self.status.set(f"矢印を解析できません: {error}")
            self.route_error = str(error)
            self.redraw_source()
            return

        if endpoints is None:
            self.guide_endpoints = None
            self.direction = None
            self.route_error = "実際の矢印を検出できません。矢印を画面に表示してください。"
            message = "矢印を探しています。実際のガイド矢印を表示してください。"
            origin_error = getattr(self, "guide_origin_error", "")
            if origin_error:
                message += f" {origin_error}。"
            self.status.set(message)
            self.redraw_source()
            return

        self.guide_endpoints = endpoints
        self.route_error = ""
        if self.origin is None:
            candidate = match_rank_to_guide_axis(
                endpoints,
                list(self.rank_centers.values()),
                self.board[3] - self.board[1],
            )
            if candidate is not None:
                direction = guide_direction_from_origin(candidate.center, endpoints)
                if math.hypot(*direction) >= 3:
                    self._set_guide_launch_point(candidate.center, direction)
                    self.selected_rank = candidate.rank
                    self.guide_origin_error = ""
                    self.mode_text.set("操作: 矢印を自動追跡中")
                    self.status.set(
                        f"{candidate.rank}の中心候補を発射位置に自動選択しました。"
                        "位置がずれている場合は「発射位置を指定」で追跡を止めて補正してください。"
                    )
                else:
                    self.direction = None
                    self.mode = "guide-origin"
                    self.mode_text.set("操作: 発射キャラクターの中心をクリック")
                    self.status.set(
                        "矢印軸を検出しましたが、発射方向を決められません。"
                        "発射キャラクターの中心をクリックしてください。"
                    )
            else:
                self.direction = None
                self.mode = "guide-origin"
                self.mode_text.set("操作: 発射キャラクターの中心をクリック")
                message = (
                    "矢印軸を検出しましたが、順位文字から発射位置を特定できません。"
                    "発射キャラクターの中心をクリックしてください。"
                )
                origin_error = getattr(self, "guide_origin_error", "")
                if origin_error:
                    message += f" {origin_error}。"
                self.status.set(message)
        else:
            self.direction = guide_direction_from_origin(self.origin, endpoints)
            if math.hypot(*self.direction) < 3:
                self.direction = None
                self.route_error = "発射位置から矢印方向を推定できません。"
                self.status.set(self.route_error)
            else:
                self.mode = None
                self.mode_text.set("操作: 矢印を自動追跡中")
                self.status.set(
                    "矢印を自動追跡中です。壁反射ルートを画面取得ごとに更新しています。"
                )
        self.redraw_source()

    def auto_detect_rank_centers(self) -> None:
        if self.frame_image is None:
            self.status.set("先に画面取得を開始してください。")
            return
        if self.board is None:
            self.status.set("先に盤面を自動検出するか、手動で指定してください。")
            return

        if self.guide_tracking:
            self._stop_guide_tracking()
        self.status.set("1st〜4thの文字を端末内で読み取り中です...")
        self.root.update_idletasks()
        try:
            candidates = detect_rank_centers(self.frame_image, self.board)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self.status.set(f"ランク文字を読み取れません: {error}")
            return

        if not candidates:
            self.rank_centers.clear()
            self.status.set(
                "ランク文字を検出できません。映像倍率を上げるか、中心を手動で指定してください。"
            )
            self.redraw_source()
            return

        self.rank_centers = {candidate.rank: candidate for candidate in candidates}
        self.origin = None
        self.direction = None
        self.selected_rank = None
        self.mode = "rank"
        self.mode_text.set("操作: 黄色の中心候補をクリックして選択")
        detected_ranks = "・".join(
            f"{candidate.rank} ({candidate.confidence:.0%})"
            for candidate in candidates
        )
        self.status.set(
            f"検出: {detected_ranks}。黄色の候補は推定位置です。"
            "黄色の丸を選択してください。位置が違う場合は「発射位置を指定」を押してください。"
        )
        self.redraw_source()

    def on_source_press(self, event: tk.Event) -> None:
        point = self._source_point(
            self.source_canvas.canvasx(event.x), self.source_canvas.canvasy(event.y)
        )
        if self.mode in ("board", "block"):
            self.drag_start = point
        elif self.mode == "direction" and self.origin is not None:
            start_distance = math.hypot(
                (point[0] - self.origin[0]) * self.preview_scale,
                (point[1] - self.origin[1]) * self.preview_scale,
            )
            if start_distance <= 24:
                self.drag_start = point
            else:
                self.drag_start = None
                self.status.set("発射位置の赤い点から進行方向へドラッグしてください。")

    def on_source_motion(self, event: tk.Event) -> None:
        point = self._source_point(
            self.source_canvas.canvasx(event.x), self.source_canvas.canvasy(event.y)
        )
        if self.mode in ("board", "block") and self.drag_start is not None:
            if self.mode == "board":
                self.redraw_source(preview_board_point=point)
            else:
                self.redraw_source(preview_block_point=point)
        elif (
            self.mode == "direction"
            and self.origin is not None
            and self.drag_start is not None
        ):
            direction = (point[0] - self.origin[0], point[1] - self.origin[1])
            if math.hypot(*direction) >= 1:
                self.direction = direction
                self.redraw_source()

    def on_source_release(self, event: tk.Event) -> None:
        if self.frame is None:
            return
        point = self._source_point(
            self.source_canvas.canvasx(event.x), self.source_canvas.canvasy(event.y)
        )
        if self.mode == "board" and self.drag_start is not None:
            x0, y0 = self.drag_start
            left, right = sorted((x0, point[0]))
            top, bottom = sorted((y0, point[1]))
            if right - left >= 8 and bottom - top >= 8:
                bounds = fit_stage_bounds(
                    (left, top, right, bottom),
                    (self.frame.width, self.frame.height),
                )
                if bounds[2] - bounds[0] >= 8 and bounds[3] - bounds[1] >= 8:
                    self.board = bounds
                    self.blocks.clear()
                    self.direction = None
                    self.rank_centers.clear()
                    self.guide_endpoints = None
                    self.selected_rank = None
                    self.status.set(
                        "壁範囲を設定しました（幅:高さ=8:9に調整）。"
                        "次に発射位置を指定してください。"
                    )
                else:
                    self.status.set(
                        "盤面の範囲が小さすぎます。もう一度ドラッグしてください。"
                    )
            else:
                self.status.set("盤面の範囲が小さすぎます。もう一度ドラッグしてください。")
            self.drag_start = None
            self.mode = None
            self.mode_text.set("操作: 待機中")
        elif self.mode == "block" and self.drag_start is not None:
            start = self.drag_start
            left, right = sorted((start[0], point[0]))
            top, bottom = sorted((start[1], point[1]))
            block = (left, top, right, bottom)
            if (
                self.board
                and self._inside(start, self.board)
                and self._inside(point, self.board)
                and right - left >= 8
                and bottom - top >= 8
            ):
                if any(self._bounds_overlap(block, existing) for existing in self.blocks):
                    self.status.set("ブロック同士は重ねて配置できません。")
                else:
                    self.blocks.append(block)
                    self.status.set(
                        f"反射ブロックを配置しました（{len(self.blocks)}個）。"
                        "続けてドラッグすると追加できます。"
                    )
            else:
                self.status.set("ブロックは盤面内に8px以上の大きさで配置してください。")
            self.drag_start = None
        elif self.mode == "block-delete":
            for index in range(len(self.blocks) - 1, -1, -1):
                if self._inside(point, self.blocks[index]):
                    del self.blocks[index]
                    self.status.set(
                        f"ブロックを削除しました。残り{len(self.blocks)}個です。"
                    )
                    break
            else:
                self.status.set("削除するブロックの内側をクリックしてください。")
        elif self.mode == "guide-origin" and self.board and self.guide_endpoints:
            if self._inside(point, self.board):
                direction = guide_direction_from_origin(point, self.guide_endpoints)
                if math.hypot(*direction) >= 3:
                    self._set_guide_launch_point(point, direction)
                else:
                    self.status.set("矢印の始点から離れた位置をクリックしてください。")
            else:
                self.status.set("発射キャラクターの中心を盤面内でクリックしてください。")
        elif self.mode == "rank":
            if self.board and self._inside(point, self.board):
                candidate = self._rank_candidate_near(point)
                if candidate:
                    self._set_launch_point(candidate.center, candidate.rank)
                else:
                    self.status.set(
                        "黄色の中心候補マーカーをクリックしてください。"
                        "手動で指定する場合は「発射位置を指定」を押してください。"
                    )
            else:
                self.status.set("発射位置は設定した盤面の内側をクリックしてください。")
        elif self.mode == "origin":
            if self.board and self._inside(point, self.board):
                self._set_launch_point(point, None)
            else:
                self.status.set("発射位置は設定した盤面の内側をクリックしてください。")
        elif (
            self.mode == "direction"
            and self.origin is not None
            and self.drag_start is not None
        ):
            direction = (point[0] - self.origin[0], point[1] - self.origin[1])
            if math.hypot(*direction) >= 3:
                self.direction = direction
                self.status.set("プレビュー上に壁反射ルートを表示中です。")
                self.mode = None
                self.mode_text.set("操作: 待機中")
            else:
                self.status.set("発射位置から進行方向へドラッグしてください。")
            self.drag_start = None
        if self.mode not in ("board", "block"):
            self.drag_start = None
        self.redraw_source(
            preview_block_point=point if self.mode == "block" else None
        )

    def _set_guide_launch_point(self, point: Point, direction: Point) -> None:
        self.origin = point
        self.direction = direction
        self.selected_rank = None
        self.mode = None
        self.mode_text.set("操作: 待機中")
        message = "矢印の向きから壁反射ルートを表示中です（シアン色）。"
        if self.guide_tracking:
            message += "矢印を自動追跡して更新します。"
        message += (
            "ずれている場合は「発射位置を指定」または「進行方向を指定」で追跡を止めて補正してください。"
        )
        self.status.set(message)

    def _set_launch_point(self, point: Point, rank: str | None) -> None:
        self.origin = point
        self.direction = None
        self.selected_rank = rank
        self.mode = "direction"
        self.mode_text.set("操作: 赤い発射位置から進行方向へドラッグ")
        if rank:
            self.status.set(
                f"{rank}を発射位置に設定しました。"
                "赤い点からドラッグして方向を決めてください。"
            )
        else:
            self.status.set(
                "発射位置を設定しました。赤い点からドラッグして方向を決めてください。"
            )

    def _source_point(self, x: float, y: float) -> Point:
        if self.frame is None:
            return 0.0, 0.0
        offset_x, offset_y = self.preview_offset
        return (
            min(self.frame.width, max(0.0, (x - offset_x) / self.preview_scale)),
            min(self.frame.height, max(0.0, (y - offset_y) / self.preview_scale)),
        )

    def on_source_canvas_resize(self, _event: tk.Event) -> None:
        self.redraw_source()

    @staticmethod
    def _inside(point: Point, bounds: Bounds) -> bool:
        left, top, right, bottom = bounds
        return left <= point[0] <= right and top <= point[1] <= bottom

    @staticmethod
    def _bounds_overlap(first: Bounds, second: Bounds) -> bool:
        return (
            max(first[0], second[0]) < min(first[2], second[2])
            and max(first[1], second[1]) < min(first[3], second[3])
        )

    def _rank_candidate_near(self, point: Point) -> RankCenter | None:
        tolerance = 20 / max(self.preview_scale, 1e-9)
        return next(
            (
                candidate
                for candidate in self.rank_centers.values()
                if math.hypot(
                    point[0] - candidate.center[0],
                    point[1] - candidate.center[1],
                )
                <= tolerance
            ),
            None,
        )

    def redraw_source(
        self,
        preview_board_point: Point | None = None,
        preview_block_point: Point | None = None,
    ) -> None:
        self.source_canvas.delete("all")
        if self.frame_image is None:
            self.source_canvas.create_text(
                24,
                24,
                anchor="nw",
                fill="#d8dee9",
                text="LetsViewのウィンドウを選択して画面取得を開始してください。",
            )
            return

        image = self.frame_image.copy()
        draw = ImageDraw.Draw(image)
        if self.board:
            draw.rectangle(self.board, outline="#4de2a8", width=4)
        for index, block in enumerate(self.blocks, start=1):
            left, top, _right, _bottom = block
            draw.rectangle(block, outline="#ffb454", width=4)
            draw.text((left + 4, top + 4), f"B{index}", fill="#ffb454")
        for candidate in self.rank_centers.values():
            left, top, right, bottom = candidate.label_bounds
            x, y = candidate.center
            color = "#ffd166" if candidate.rank != self.selected_rank else "#ff5d73"
            radius = max(8, int(min(image.size) * 0.012))
            draw.rectangle((left, top, right, bottom), outline=color, width=2)
            draw.ellipse(
                (x - radius, y - radius, x + radius, y + radius),
                outline=color,
                width=3,
            )
            draw.text(
                (x + radius, y - radius),
                f"{candidate.rank} {candidate.confidence:.0%}",
                fill=color,
            )
        if self.guide_endpoints:
            first = self.guide_endpoints.first
            second = self.guide_endpoints.second
            draw.line((first, second), fill="#ffb454", width=4)
            for label, (x, y) in zip(("A", "B"), (first, second)):
                radius = max(8, int(min(image.size) * 0.012))
                draw.ellipse(
                    (x - radius, y - radius, x + radius, y + radius),
                    outline="#ffb454",
                    width=3,
                )
                draw.text((x + radius, y - radius), label, fill="#ffb454")
        if self.mode == "board" and self.drag_start and preview_board_point:
            draw.rectangle(
                (*self.drag_start, *preview_board_point), outline="#f2c14e", width=3
            )
        if self.mode == "block" and self.drag_start and preview_block_point:
            draw.rectangle(
                (*self.drag_start, *preview_block_point), outline="#ffb454", width=3
            )
        if self.origin:
            radius = max(8, int(min(image.size) * 0.012))
            x, y = self.origin
            draw.ellipse(
                (x - radius, y - radius, x + radius, y + radius),
                fill="#ff5d73",
                outline="white",
                width=2,
            )

        if self.board and self.origin and self.direction:
            segments = self._trace_segments()
            line_width = max(4, int(min(image.size) * 0.004))
            for index, (start, end) in enumerate(segments):
                draw.line((start, end), fill="#52d8ff", width=line_width)
                if index < len(segments) - 1:
                    radius = max(5, line_width)
                    x, y = end
                    draw.ellipse(
                        (x - radius, y - radius, x + radius, y + radius),
                        fill="#ffd166",
                        outline="white",
                    )
        if self.route_error:
            draw.text((10, 10), f"ルート計算不可: {self.route_error}", fill="#ff6b6b")

        viewport_width = max(100, self.source_canvas.winfo_width())
        viewport_height = max(100, self.source_canvas.winfo_height())
        fit_scale = min(
            viewport_width / self.frame.width,
            viewport_height / self.frame.height,
            1.0,
        )
        self.preview_scale = fit_scale * max(0.4, min(2.0, self.zoom_percent.get() / 100))
        display_size = (
            max(1, round(self.frame.width * self.preview_scale)),
            max(1, round(self.frame.height * self.preview_scale)),
        )
        if image.size != display_size:
            image = image.resize(display_size, Image.Resampling.LANCZOS)
        offset_x = max(0, (viewport_width - image.width) / 2)
        offset_y = max(0, (viewport_height - image.height) / 2)
        self.preview_offset = (offset_x, offset_y)
        self.capture_photo = ImageTk.PhotoImage(image)
        self.source_canvas.configure(
            scrollregion=(
                0,
                0,
                max(viewport_width, offset_x + image.width),
                max(viewport_height, offset_y + image.height),
            )
        )
        self.source_canvas.create_image(
            offset_x, offset_y, anchor="nw", image=self.capture_photo
        )

    def _bounce_count_value(self) -> int:
        try:
            return max(1, min(30, int(self.bounce_count.get())))
        except (ValueError, tk.TclError):
            return 5

    def _trace_segments(self) -> list[tuple[Point, Point]]:
        if self.board is None or self.origin is None or self.direction is None:
            self.route_error = ""
            return []
        try:
            segments = trace_reflections(
                self.board,
                self.origin,
                self.direction,
                self._bounce_count_value(),
                tuple(self.blocks),
            )
        except ValueError as error:
            self.route_error = str(error)
            return []
        self.route_error = ""
        return segments

    def close(self) -> None:
        self.running = False
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    PredictorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
