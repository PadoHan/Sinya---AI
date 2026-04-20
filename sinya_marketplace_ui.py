"""
신야 마켓플레이스 Tkinter UI (sinya_marketplace_ui.py)
=======================================================
MarketplaceWindow — 플러그인 마켓 브라우저 팝업 창
SellerWindow      — 판매자 대시보드 팝업
ReviewWindow      — 리뷰 작성 팝업
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading

try:
    from sinya_marketplace import (
        MarketCatalog, MarketInstaller, ExpertSystem, BuyerProtection,
        SellerDashboard, PackageMarket, CATEGORIES, PlatformRevenue
    )
    HAS_MARKET = True
except Exception:
    HAS_MARKET = False


# ── 공통 색상 ───────────────────────────────────────────────
BG     = "#1e2130"
BG2    = "#252a3d"
ACCENT = "#00E676"
TEXT   = "#cdd6f4"
MUTED  = "#8892b0"
BORDER = "#3a4060"
RED    = "#f38ba8"


class MarketplaceWindow:
    """
    플러그인 마켓 브라우저.
    app.open_marketplace() 또는 독립 실행 가능.
    """

    def __init__(self, parent, app=None):
        if not HAS_MARKET:
            messagebox.showwarning("오류", "sinya_marketplace 모듈이 없어요.")
            return

        self.app       = app
        self.win       = tk.Toplevel(parent)
        self.win.title("🛍️ 신야 플러그인 마켓")
        self.win.geometry("860x620")
        self.win.configure(bg=BG)
        self.win.resizable(True, True)

        self._plugins  = []
        self._selected = None

        self._build_ui()
        self._search("")   # 전체 로드

    # ── UI 빌드 ─────────────────────────────────────────────
    def _build_ui(self):
        # ── 상단 헤더 ──
        header = tk.Frame(self.win, bg=BG, pady=10)
        header.pack(fill="x", padx=20)

        tk.Label(header, text="🛍️ 신야 플러그인 마켓",
                 bg=BG, fg=TEXT, font=("맑은 고딕", 14, "bold")).pack(side="left")

        # 판매자 대시보드 버튼
        tk.Button(header, text="📊 판매자 대시보드",
                  bg=BG2, fg=MUTED, relief="flat", padx=10,
                  command=self._open_seller).pack(side="right", padx=4)

        # ── 검색 바 ──
        search_frame = tk.Frame(self.win, bg=BG, pady=6)
        search_frame.pack(fill="x", padx=20)

        self.search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame, textvariable=self.search_var,
            bg=BG2, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("맑은 고딕", 11), bd=0
        )
        search_entry.pack(side="left", fill="x", expand=True,
                          ipady=8, padx=(0, 8))
        search_entry.insert(0, "플러그인 검색...")
        search_entry.bind("<FocusIn>",  lambda e: search_entry.delete(0, "end"))
        search_entry.bind("<Return>",   lambda e: self._search(self.search_var.get()))

        tk.Button(search_frame, text="검색", bg=ACCENT, fg="black",
                  font=("맑은 고딕", 10, "bold"), relief="flat", padx=12, pady=6,
                  command=lambda: self._search(self.search_var.get())).pack(side="left")

        # ── 필터 바 ──
        filter_frame = tk.Frame(self.win, bg=BG, pady=4)
        filter_frame.pack(fill="x", padx=20)

        # 카테고리
        self.cat_var = tk.StringVar(value="전체")
        tk.Label(filter_frame, text="카테고리:", bg=BG, fg=MUTED,
                 font=("맑은 고딕", 9)).pack(side="left")
        cat_menu = ttk.Combobox(filter_frame, textvariable=self.cat_var,
                                values=["전체"] + CATEGORIES, width=14, state="readonly")
        cat_menu.pack(side="left", padx=(4, 12))
        cat_menu.bind("<<ComboboxSelected>>",
                      lambda e: self._search(self.search_var.get()))

        # 정렬
        self.sort_var = tk.StringVar(value="downloads")
        tk.Label(filter_frame, text="정렬:", bg=BG, fg=MUTED,
                 font=("맑은 고딕", 9)).pack(side="left")
        sort_menu = ttk.Combobox(
            filter_frame, textvariable=self.sort_var,
            values=["downloads", "rating", "price", "newest"],
            width=12, state="readonly"
        )
        sort_menu.pack(side="left", padx=4)
        sort_menu.bind("<<ComboboxSelected>>",
                       lambda e: self._search(self.search_var.get()))

        # 무료만
        self.free_var = tk.BooleanVar(value=False)
        tk.Checkbutton(filter_frame, text="무료만", variable=self.free_var,
                       bg=BG, fg=MUTED, selectcolor=BG2,
                       command=lambda: self._search(self.search_var.get())).pack(side="left", padx=8)

        # ── 메인 레이아웃 (목록 + 상세) ──
        main = tk.Frame(self.win, bg=BG)
        main.pack(fill="both", expand=True, padx=20, pady=(4, 0))

        # 목록
        list_frame = tk.Frame(main, bg=BG, width=380)
        list_frame.pack(side="left", fill="both", expand=True)
        list_frame.pack_propagate(False)

        self.listbox = tk.Listbox(
            list_frame, bg=BG2, fg=TEXT, selectbackground=ACCENT,
            selectforeground="black", relief="flat", activestyle="none",
            font=("맑은 고딕", 10), bd=0, highlightthickness=0,
            selectmode="single"
        )
        sb = tk.Scrollbar(list_frame, orient="vertical",
                          command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        # 상세 패널
        detail_frame = tk.Frame(main, bg=BG2, width=420, bd=0,
                                highlightthickness=1,
                                highlightbackground=BORDER)
        detail_frame.pack(side="right", fill="both", padx=(12, 0))
        detail_frame.pack_propagate(False)

        self.detail_text = tk.Text(
            detail_frame, bg=BG2, fg=TEXT, wrap="word",
            relief="flat", font=("맑은 고딕", 10), bd=0,
            state="disabled", padx=14, pady=14
        )
        self.detail_text.pack(fill="both", expand=True)

        # 설치/구매 버튼
        btn_frame = tk.Frame(detail_frame, bg=BG2)
        btn_frame.pack(fill="x", padx=14, pady=10)

        self.install_btn = tk.Button(
            btn_frame, text="⬇ 설치하기", bg=ACCENT, fg="black",
            font=("맑은 고딕", 11, "bold"), relief="flat", pady=8,
            command=self._install_selected
        )
        self.install_btn.pack(fill="x")

        self.review_btn = tk.Button(
            btn_frame, text="✍ 리뷰 쓰기", bg=BG, fg=MUTED,
            font=("맑은 고딕", 9), relief="flat", pady=4,
            command=self._write_review
        )
        self.review_btn.pack(fill="x", pady=(4, 0))

        # ── 상태 바 ──
        self.status_var = tk.StringVar(value="로딩 중...")
        tk.Label(self.win, textvariable=self.status_var,
                 bg=BG, fg=MUTED, font=("맑은 고딕", 8),
                 anchor="w").pack(fill="x", padx=20, pady=4)

    # ── 검색 ────────────────────────────────────────────────
    def _search(self, query: str):
        if query == "플러그인 검색...":
            query = ""
        category = self.cat_var.get()
        sort     = self.sort_var.get()
        free     = self.free_var.get()

        self._plugins = MarketCatalog.search_plugins(
            query=query, category=category,
            free_only=free, sort=sort
        )
        self.listbox.delete(0, "end")
        for p in self._plugins:
            price = "무료" if p.get("price", 0) == 0 else f"${p['price']}"
            badge = ExpertSystem.get_badge(p.get("author_level", "일반"))
            self.listbox.insert(
                "end",
                f"  {badge} {p['name']}  [{price}]  ★{p.get('rating',0):.1f}"
            )
        self.status_var.set(f"검색 결과: {len(self._plugins)}개")
        if self._plugins:
            self.listbox.selection_set(0)
            self._show_detail(self._plugins[0])

    # ── 선택 ────────────────────────────────────────────────
    def _on_select(self, event):
        sel = self.listbox.curselection()
        if not sel or sel[0] >= len(self._plugins):
            return
        p = self._plugins[sel[0]]
        self._selected = p
        self._show_detail(p)

    def _show_detail(self, p: dict):
        self._selected = p
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")

        badge   = ExpertSystem.get_badge(p.get("author_level","일반"))
        price   = "무료" if p.get("price", 0) == 0 else f"${p['price']}"
        rating  = f"★{p.get('rating',0):.1f}"
        dl      = f"↓{p.get('downloads',0):,}"

        self.detail_text.insert("end", f"{badge} {p.get('name','')}\n", "title")
        self.detail_text.insert("end", f"v{p.get('version','1.0')}  by {p.get('author','?')}\n\n")
        self.detail_text.insert("end", f"{p.get('description','')}\n\n")
        self.detail_text.insert("end", f"💰 {price}   {rating}  {dl}\n")
        self.detail_text.insert("end", f"🏷️ {p.get('category','')}   플랜: {p.get('min_plan','free')}\n\n")

        # 리뷰
        reviews = BuyerProtection.get_reviews(p.get("id",""))
        if reviews:
            self.detail_text.insert("end", f"─── 최근 리뷰 ({len(reviews)}개) ───\n")
            for r in reviews[-3:]:
                stars = "★" * r["rating"] + "☆" * (5 - r["rating"])
                self.detail_text.insert("end", f"{stars}\n{r.get('text','')[:60]}\n\n")

        self.detail_text.tag_configure("title",
            font=("맑은 고딕", 13, "bold"), foreground=TEXT)
        self.detail_text.configure(state="disabled")

        # 버튼 상태
        price_val = p.get("price", 0)
        btn_txt = "⬇ 설치하기" if price_val == 0 else f"💳 ${price_val} 구매 후 설치"
        self.install_btn.configure(text=btn_txt)

    # ── 설치 ────────────────────────────────────────────────
    def _install_selected(self):
        if not self._selected:
            return
        p   = self._selected
        pid = p.get("id", "")

        self.install_btn.configure(text="설치 중...", state="disabled")

        def _do_install():
            result = MarketInstaller.install_from_catalog(pid, self.app)
            self.win.after(0, lambda r=result: self._on_install_done(r))

        threading.Thread(target=_do_install, daemon=True).start()

    def _on_install_done(self, result: str):
        self.install_btn.configure(text="⬇ 설치하기", state="normal")
        messagebox.showinfo("설치 결과", result, parent=self.win)
        if self.app:
            self.app.append_msg("🛍️ 마켓", result)

    # ── 리뷰 ────────────────────────────────────────────────
    def _write_review(self):
        if not self._selected:
            return
        ReviewWindow(self.win, self._selected, self.app)

    def _open_seller(self):
        SellerWindow(self.win, self.app)


# ============================================================
# 📊 판매자 대시보드 창
# ============================================================
class SellerWindow:
    def __init__(self, parent, app=None):
        self.win = tk.Toplevel(parent)
        self.win.title("📊 판매자 대시보드")
        self.win.geometry("520x480")
        self.win.configure(bg=BG)
        self.app = app
        self._build()

    def _build(self):
        tk.Label(self.win, text="📊 판매자 대시보드",
                 bg=BG, fg=TEXT, font=("맑은 고딕", 13, "bold"),
                 pady=14).pack()

        try:
            from sinya_network import SinyaIDManager
            anon_id = SinyaIDManager.get_my_id() or "local"
        except Exception:
            anon_id = "local"

        summary = SellerDashboard.get_summary(anon_id)
        txt = tk.Text(self.win, bg=BG2, fg=TEXT, relief="flat",
                      font=("맑은 고딕", 10), bd=0, padx=16, pady=12,
                      state="disabled", height=14)
        txt.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        txt.configure(state="normal")
        txt.insert("end", summary)
        txt.configure(state="disabled")

        # 플랫폼 수익 (디버그용)
        btn_frame = tk.Frame(self.win, bg=BG)
        btn_frame.pack(fill="x", padx=16, pady=8)

        tk.Button(btn_frame, text="💰 플랫폼 전체 수익",
                  bg=BG2, fg=MUTED, relief="flat", padx=10, pady=6,
                  command=self._show_platform).pack(side="left")
        tk.Button(btn_frame, text="전문가 인증 신청",
                  bg=ACCENT, fg="black", font=("맑은 고딕", 9, "bold"),
                  relief="flat", padx=10, pady=6,
                  command=self._apply_expert).pack(side="right")

    def _show_platform(self):
        msg = PlatformRevenue.full_summary()
        messagebox.showinfo("플랫폼 수익", msg, parent=self.win)

    def _apply_expert(self):
        try:
            from sinya_network import SinyaIDManager
            from sinya_marketplace import ExpertSystem
            anon_id = SinyaIDManager.get_my_id() or "local"
            msg = ExpertSystem.apply(anon_id, "신야 사용자", "자동화/AI")
        except Exception as e:
            msg = f"오류: {e}"
        messagebox.showinfo("전문가 인증", msg, parent=self.win)


# ============================================================
# ✍️ 리뷰 작성 창
# ============================================================
class ReviewWindow:
    def __init__(self, parent, plugin: dict, app=None):
        self.plugin = plugin
        self.app    = app
        self.win    = tk.Toplevel(parent)
        self.win.title(f"✍ 리뷰 — {plugin.get('name','')}")
        self.win.geometry("400x340")
        self.win.configure(bg=BG)
        self._build()

    def _build(self):
        tk.Label(self.win, text=f"'{self.plugin.get('name','')}' 리뷰 작성",
                 bg=BG, fg=TEXT, font=("맑은 고딕", 12, "bold"),
                 pady=12).pack()

        # 별점
        star_frame = tk.Frame(self.win, bg=BG)
        star_frame.pack()
        tk.Label(star_frame, text="별점:", bg=BG, fg=MUTED,
                 font=("맑은 고딕", 10)).pack(side="left")
        self.rating_var = tk.IntVar(value=5)
        for i in range(1, 6):
            tk.Radiobutton(star_frame, text=f"★{i}", variable=self.rating_var,
                           value=i, bg=BG, fg=TEXT, selectcolor=BG,
                           font=("맑은 고딕", 10)).pack(side="left")

        # 텍스트
        tk.Label(self.win, text="리뷰 내용:", bg=BG, fg=MUTED,
                 font=("맑은 고딕", 9), pady=6).pack()
        self.text_box = tk.Text(self.win, bg=BG2, fg=TEXT, relief="flat",
                                font=("맑은 고딕", 10), bd=0,
                                height=6, padx=10, pady=8,
                                insertbackground=TEXT)
        self.text_box.pack(fill="x", padx=16)

        # 제출
        tk.Button(self.win, text="리뷰 등록",
                  bg=ACCENT, fg="black", font=("맑은 고딕", 10, "bold"),
                  relief="flat", pady=8, command=self._submit).pack(
            fill="x", padx=16, pady=12)

    def _submit(self):
        rating = self.rating_var.get()
        text   = self.text_box.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("입력 오류", "리뷰 내용을 입력해주세요.", parent=self.win)
            return
        try:
            from sinya_network import SinyaIDManager
            buyer_id = SinyaIDManager.get_my_id() or "local"
        except Exception:
            buyer_id = "local"

        result = BuyerProtection.add_review(
            buyer_id, self.plugin.get("id",""), rating, text
        )
        messagebox.showinfo("리뷰 등록", result, parent=self.win)
        if self.app:
            self.app.append_msg("⭐ 리뷰", result)
        self.win.destroy()


# ============================================================
# 🎯 공개 API
# ============================================================
def open_marketplace(parent, app=None):
    """마켓플레이스 창 열기"""
    MarketplaceWindow(parent, app)


def open_seller_dashboard(parent, app=None):
    """판매자 대시보드 창 열기"""
    SellerWindow(parent, app)
