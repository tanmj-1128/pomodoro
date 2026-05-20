import customtkinter as ctk
import tkinter as tk
import winsound
import threading

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# 三种模式及对应时长（秒）
MODES = {"专注": 25 * 60, "短休息": 5 * 60, "长休息": 15 * 60}
# 每种模式的主题色
COLORS = {"专注": "#e94560", "短休息": "#0f9b8e", "长休息": "#4a90d9"}
# 结束提示音频率序列：专注结束升调，休息结束降调
BEEPS = {
    "专注_end": [523, 659, 784],
    "break_end": [784, 659, 523],
}


class PomodoroApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("番茄钟")
        self.geometry("400x640")
        self.resizable(False, False)
        self.configure(fg_color="#1a1a2e")

        # 当前模式与计时状态
        self.mode = "专注"
        self.time_left = MODES[self.mode]   # 剩余秒数
        self.total_time = MODES[self.mode]  # 本阶段总秒数（用于计算进度）
        self.running = False
        self.timer_id = None   # after() 返回的调度 ID，用于取消

        # 累计统计
        self.pomodoros = 0      # 完成的番茄数
        self.focus_minutes = 0  # 累计专注分钟数

        self._build_ui()
        self._update_display()

    # ── UI 构建 ────────────────────────────────────────────────────────

    def _build_ui(self):
        # 顶部标题
        ctk.CTkLabel(
            self, text="🍅  番茄钟",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#e94560",
        ).pack(pady=(24, 16))

        # 模式切换按钮行
        tab_frame = ctk.CTkFrame(self, fg_color="transparent")
        tab_frame.pack(pady=(0, 18))
        self.mode_btns = {}
        for name in MODES:
            b = ctk.CTkButton(
                tab_frame, text=name, width=96, height=34, corner_radius=17,
                font=ctk.CTkFont(size=13),
                # 当前模式高亮，其他置灰
                fg_color=COLORS[name] if name == self.mode else "#16213e",
                hover_color=COLORS[name],
                command=lambda m=name: self._set_mode(m),
            )
            b.pack(side="left", padx=5)
            self.mode_btns[name] = b

        # 圆形进度环 Canvas
        self.canvas = tk.Canvas(self, width=230, height=230, bg="#1a1a2e", highlightthickness=0)
        self.canvas.pack(pady=4)

        # 状态文字（显示当前任务名或阶段提示）
        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(self, textvariable=self.status_var, font=ctk.CTkFont(size=12),
                     text_color="#888888").pack(pady=(4, 0))

        # 控制按钮区：重置 / 开始暂停 / 跳过
        ctrl = ctk.CTkFrame(self, fg_color="transparent")
        ctrl.pack(pady=14)

        self.btn_reset = ctk.CTkButton(
            ctrl, text="↺", width=50, height=50, corner_radius=25,
            font=ctk.CTkFont(size=20), fg_color="#16213e", hover_color="#1e2a50",
            command=self._reset,
        )
        self.btn_reset.pack(side="left", padx=8)

        self.btn_start = ctk.CTkButton(
            ctrl, text="开始", width=130, height=50, corner_radius=25,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color=COLORS[self.mode], hover_color=COLORS[self.mode],
            command=self._toggle,
        )
        self.btn_start.pack(side="left", padx=8)

        self.btn_skip = ctk.CTkButton(
            ctrl, text="⏭", width=50, height=50, corner_radius=25,
            font=ctk.CTkFont(size=20), fg_color="#16213e", hover_color="#1e2a50",
            command=self._skip,
        )
        self.btn_skip.pack(side="left", padx=8)

        # 统计卡片：番茄数 / 专注时长 / 下一阶段
        stats = ctk.CTkFrame(self, fg_color="#16213e", corner_radius=16)
        stats.pack(padx=36, pady=8, fill="x")

        self.lbl_pomodoros = self._stat_widget(stats, "0", "番茄数")
        self.lbl_focus = self._stat_widget(stats, "0m", "专注时长")
        self.lbl_next = self._stat_widget(stats, "短休息", "下一阶段")

        # 任务输入框（可选）
        self.task_entry = ctk.CTkEntry(
            self, placeholder_text="当前任务（可选）",
            width=300, height=40, corner_radius=12,
            font=ctk.CTkFont(size=13),
        )
        self.task_entry.pack(pady=14)

    def _stat_widget(self, parent, value, label):
        """创建一个统计项：大号数值 + 小号说明文字"""
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(side="left", expand=True, pady=14)
        v = ctk.CTkLabel(f, text=value, font=ctk.CTkFont(size=24, weight="bold"),
                         text_color="#e94560")
        v.pack()
        ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=11),
                     text_color="#666666").pack()
        return v  # 返回数值标签，供后续动态更新

    # ── 绘制 ────────────────────────────────────────────────────────────

    def _draw_ring(self):
        """在 Canvas 上绘制圆形进度环和时间文字"""
        self.canvas.delete("all")
        cx, cy, r = 115, 115, 98
        color = COLORS[self.mode]

        # 底层灰色完整圆环
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                outline="#16213e", width=14)
        # 彩色进度弧（从 12 点钟方向顺时针绘制）
        progress = self.time_left / self.total_time
        if progress > 0:
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=360 * progress,
                outline=color, width=14, style="arc",
            )
        # 中心时间文字
        mm = self.time_left // 60
        ss = self.time_left % 60
        self.canvas.create_text(cx, cy - 14, text=f"{mm:02d}:{ss:02d}",
                                fill="#eeeeee", font=("Segoe UI", 38, "bold"))
        # 中心模式标签
        self.canvas.create_text(cx, cy + 28, text=self.mode,
                                fill="#888888", font=("Segoe UI", 12))

    def _update_display(self):
        """刷新 Canvas 和窗口标题栏时间"""
        self._draw_ring()
        mm = self.time_left // 60
        ss = self.time_left % 60
        self.title(f"{mm:02d}:{ss:02d}  {self.mode} | 番茄钟")

    # ── 计时逻辑 ────────────────────────────────────────────────────────

    def _set_mode(self, mode, auto_start=False):
        """切换到指定模式，重置计时状态；auto_start=True 时自动开始"""
        self._cancel_timer()
        self.mode = mode
        self.time_left = MODES[mode]
        self.total_time = MODES[mode]
        self.running = False
        self.btn_start.configure(text="开始", fg_color=COLORS[mode], hover_color=COLORS[mode])
        self.status_var.set("")
        # 更新模式按钮高亮
        for name, btn in self.mode_btns.items():
            btn.configure(fg_color=COLORS[name] if name == mode else "#16213e")
        # 更新"下一阶段"统计项
        next_mode = "短休息" if mode == "专注" else "专注"
        self.lbl_next.configure(text=next_mode)
        self._update_display()
        if auto_start:
            self._start()

    def _toggle(self):
        """开始/暂停切换"""
        if self.running:
            self._cancel_timer()
            self.running = False
            self.btn_start.configure(text="继续")
        else:
            self._start()

    def _start(self):
        """启动计时，读取任务名并显示"""
        self.running = True
        self.btn_start.configure(text="暂停")
        task = self.task_entry.get().strip()
        if task:
            self.status_var.set(f"📝  {task}")
        self._tick()

    def _tick(self):
        """每秒递归调用一次，驱动倒计时；归零时触发结束逻辑"""
        if not self.running:
            return
        if self.time_left > 0:
            self.time_left -= 1
            self._update_display()
            # 用 after() 非阻塞调度下一秒，不占用主线程
            self.timer_id = self.after(1000, self._tick)
        else:
            self.running = False
            self._on_end()

    def _cancel_timer(self):
        """取消待执行的 after() 调度"""
        if self.timer_id:
            self.after_cancel(self.timer_id)
            self.timer_id = None

    def _reset(self):
        """重置当前阶段到初始时间，不切换模式"""
        self._cancel_timer()
        self.running = False
        self.time_left = self.total_time
        self.btn_start.configure(text="开始")
        self.status_var.set("")
        self._update_display()

    def _skip(self):
        """跳过当前阶段，直接切换到下一阶段（不自动启动）"""
        self._cancel_timer()
        self.running = False
        next_mode = "短休息" if self.mode == "专注" else "专注"
        self._set_mode(next_mode)

    def _on_end(self):
        """阶段结束处理：播放提示音、更新统计、延迟 1.6 秒后自动切换"""
        self._play_sound()
        if self.mode == "专注":
            # 更新番茄数和专注时长
            self.pomodoros += 1
            self.focus_minutes += 25
            self.lbl_pomodoros.configure(text=str(self.pomodoros))
            focus_text = (f"{self.focus_minutes / 60:.1f}h"
                          if self.focus_minutes >= 60 else f"{self.focus_minutes}m")
            self.lbl_focus.configure(text=focus_text)
            # 每完成 4 个番茄切换长休息，否则短休息
            if self.pomodoros % 4 == 0:
                self.status_var.set("🎉  完成 4 个番茄！好好休息~")
                self.after(1600, lambda: self._set_mode("长休息", auto_start=True))
            else:
                self.status_var.set("✅  专注结束！短暂休息一下")
                self.after(1600, lambda: self._set_mode("短休息", auto_start=True))
        else:
            # 休息结束后回到专注，等待用户手动开始
            self.status_var.set("☕  休息结束，继续出发！")
            self.after(1600, lambda: self._set_mode("专注"))

    def _play_sound(self):
        """在后台线程播放 beep 提示音，避免阻塞 UI"""
        key = "专注_end" if self.mode == "专注" else "break_end"
        freqs = BEEPS[key]

        def _beep():
            for f in freqs:
                winsound.Beep(f, 200)

        threading.Thread(target=_beep, daemon=True).start()


if __name__ == "__main__":
    app = PomodoroApp()
    app.mainloop()
