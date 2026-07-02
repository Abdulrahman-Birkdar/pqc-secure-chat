import queue
import threading
import tkinter as tk
from chat_client import ChatClient

# ---- palette (taken from the mock-up) -----------------------------------
BG       = "#E8E0CC"   # chat background (cream)
BUBBLE   = "#F4EEDE"   # message bubble fill
HEADER   = "#F5CE8B"   # top bar + send button (warm orange)
BROWN    = "#5A3E2C"   # outlines, text, person icons
ENTRY_BG = "#F4EEDE"
ERR      = "#9C3B2E"
FONT     = "Segoe UI"


def round_rect(canvas, x1, y1, x2, y2, r, **kwargs):
    """Draw a rounded rectangle on a Tk canvas (smoothed polygon)."""
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kwargs)


class RoundButton(tk.Canvas):
    """A simple rounded button drawn on a canvas (matches the 'Send' button)."""
    def __init__(self, parent, text, command, width=92, height=40,
                 fill=HEADER, fg=BROWN, outline=BROWN):
        super().__init__(parent, width=width, height=height,
                         bg=parent.cget("bg"), highlightthickness=0)
        self.command = command
        r = height // 2 - 2
        round_rect(self, 2, 2, width - 2, height - 2, r,
                   fill=fill, outline=outline, width=2)
        self.create_text(width // 2, height // 2, text=text,
                         fill=fg, font=(FONT, 12, "bold"))
        self.bind("<Button-1>", lambda e: self.command())
        self.configure(cursor="hand2")


class ChatGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Secure Chat")
        self.root.configure(bg=BROWN)
        self.root.geometry("430x580")
        self.root.minsize(360, 480)

        self.events = queue.Queue()   # background-thread -> UI bridge
        self.client = None
        self.username = None

        # brown outer border, cream inside
        self.container = tk.Frame(self.root, bg=BG)
        self.container.pack(fill="both", expand=True, padx=5, pady=5)

        self._build_login()
        self.root.after(100, self._poll_events)

    # ===================================================================
    #  LOGIN SCREEN
    # ===================================================================
    def _build_login(self):
        self.login = tk.Frame(self.container, bg=BG)
        self.login.pack(fill="both", expand=True)

        tk.Frame(self.login, bg=HEADER, height=46).pack(fill="x")

        card = tk.Frame(self.login, bg=BG)
        card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(card, text="Secure Chat", bg=BG, fg=BROWN,
                 font=(FONT, 20, "bold")).pack(pady=(0, 4))
        tk.Label(card, text="post-quantum encrypted", bg=BG, fg=BROWN,
                 font=(FONT, 9)).pack(pady=(0, 18))

        self._field_label(card, "Username")
        self.in_user = self._field_entry(card)

        self._field_label(card, "Server IP")
        self.in_ip = self._field_entry(card)
        self.in_ip.insert(0, "10.2.0.2")

        self._field_label(card, "Port")
        self.in_port = self._field_entry(card)
        self.in_port.insert(0, "8181")

        self.login_msg = tk.Label(card, text="", bg=BG, fg=ERR,
                                  font=(FONT, 9))
        self.login_msg.pack(pady=(10, 4))

        RoundButton(card, "Connect", self._do_connect,
                    width=140, height=42).pack(pady=(4, 0))

        self.in_user.focus_set()
        self.root.bind("<Return>", lambda e: self._do_connect())

    def _field_label(self, parent, text):
        tk.Label(parent, text=text, bg=BG, fg=BROWN, anchor="w",
                 font=(FONT, 9, "bold")).pack(fill="x", pady=(8, 2))

    def _field_entry(self, parent):
        e = tk.Entry(parent, width=26, bg=ENTRY_BG, fg=BROWN,
                     insertbackground=BROWN, relief="flat", font=(FONT, 11),
                     highlightthickness=2, highlightbackground=BROWN,
                     highlightcolor=BROWN)
        e.pack(ipady=5)
        return e

    def _do_connect(self):
        user = self.in_user.get().strip()
        ip = self.in_ip.get().strip()
        port = self.in_port.get().strip()
        if not user:
            self.login_msg.config(text="please enter a username")
            return
        try:
            port = int(port)
        except ValueError:
            self.login_msg.config(text="port must be a number")
            return

        self.login_msg.config(text="connecting...")
        self.username = user
        self.client = ChatClient(
            ip, port, user,
            on_message=self._bg_on_message,
            on_status=self._bg_on_status,
        )
        threading.Thread(target=self._connect_worker, daemon=True).start()

    def _connect_worker(self):
        try:
            self.client.connect()
            self.events.put(("connected",))
        except Exception as e:
            self.events.put(("connect_failed", str(e)))

    # ===================================================================
    #  CHAT SCREEN
    # ===================================================================
    def _build_chat(self):
        self.login.destroy()
        self.root.unbind("<Return>")

        # top bar (shows who you are)
        header = tk.Frame(self.container, bg=HEADER, height=46)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text=f"  {self.username}", bg=HEADER, fg=BROWN,
                 font=(FONT, 12, "bold")).pack(side="left", padx=8)

        # scrollable message area
        body = tk.Frame(self.container, bg=BG)
        body.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(body, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb = tk.Scrollbar(body, command=self.canvas.yview)
        sb.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=sb.set)

        self.msgs = tk.Frame(self.canvas, bg=BG)
        self.win = self.canvas.create_window((0, 0), window=self.msgs,
                                             anchor="nw")
        self.msgs.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(
            self.win, width=e.width))
        self._bind_wheel()

        # separator above input bar
        tk.Frame(self.container, bg=BROWN, height=2).pack(fill="x")

        # input bar (entry + Send button, bottom-right like the mock-up)
        bar = tk.Frame(self.container, bg=BG)
        bar.pack(fill="x", pady=8, padx=8)

        self.entry = tk.Entry(bar, bg=ENTRY_BG, fg=BROWN,
                              insertbackground=BROWN, relief="flat",
                              font=(FONT, 12), highlightthickness=2,
                              highlightbackground=BROWN, highlightcolor=BROWN)
        self.entry.pack(side="left", fill="x", expand=True, ipady=7,
                        padx=(0, 8))
        self.entry.bind("<Return>", lambda e: self._send())
        self.entry.focus_set()

        RoundButton(bar, "Send", self._send,
                    width=86, height=40).pack(side="right")

    def _bind_wheel(self):
        self.canvas.bind_all("<MouseWheel>",
                             lambda e: self.canvas.yview_scroll(
                                 int(-e.delta / 120), "units"))
        self.canvas.bind_all("<Button-4>",
                             lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>",
                             lambda e: self.canvas.yview_scroll(1, "units"))

    # ----- message widgets ------------------------------------------------
    def _avatar(self, parent, name):
        """Little brown person icon with the username printed underneath."""
        f = tk.Frame(parent, bg=BG)
        c = tk.Canvas(f, width=46, height=44, bg=BG, highlightthickness=0)
        c.create_oval(17, 6, 29, 18, fill=BROWN, outline=BROWN)          # head
        c.create_arc(11, 20, 35, 46, start=0, extent=180,
                     style=tk.CHORD, fill=BROWN, outline=BROWN)           # body
        c.pack()
        tk.Label(f, text=name, bg=BG, fg=BROWN,
                 font=(FONT, 8, "bold"), wraplength=70).pack()
        return f

    def _bubble(self, parent, text):
        """Rounded brown-outlined bubble that hugs the text."""
        c = tk.Canvas(parent, bg=BG, highlightthickness=0)
        tmp = c.create_text(0, 0, text=text, font=(FONT, 11),
                            width=240, anchor="nw")
        x1, y1, x2, y2 = c.bbox(tmp)
        c.delete(tmp)
        tw, th = x2 - x1, y2 - y1
        px, py = 14, 10
        bw, bh = tw + 2 * px, th + 2 * py
        c.config(width=bw, height=bh)
        round_rect(c, 1, 1, bw - 2, bh - 2, 14,
                   fill=BUBBLE, outline=BROWN, width=2)
        c.create_text(px, py, text=text, font=(FONT, 11),
                      fill=BROWN, width=240, anchor="nw")
        return c

    def add_message(self, sender, text, is_self):
        row = tk.Frame(self.msgs, bg=BG)
        row.pack(fill="x", padx=10, pady=7)

        group = tk.Frame(row, bg=BG)
        group.pack(side="right" if is_self else "left")

        avatar = self._avatar(group, sender)
        bubble = self._bubble(group, text)

        if is_self:                         # my messages: bubble then icon (right)
            bubble.pack(side="left", padx=(0, 6), anchor="n")
            avatar.pack(side="left", anchor="n")
        else:                               # their messages: icon then bubble (left)
            avatar.pack(side="left", anchor="n")
            bubble.pack(side="left", padx=(6, 0), anchor="n")

        # keep the newest message in view
        self.canvas.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _send(self):
        text = self.entry.get().strip()
        if not text:
            return
        ok = self.client.send_message(text)
        if ok:
            self.add_message(self.username, text, is_self=True)
            self.entry.delete(0, "end")
        # if not ok: no secure session yet -> text kept, notice goes to console

    # ===================================================================
    #  THREAD BRIDGE  (Tkinter is not thread-safe -> route via a queue)
    # ===================================================================
    def _bg_on_message(self, sender, text):
        self.events.put(("msg", sender, text))

    def _bg_on_status(self, text):
        self.events.put(("status", text))

    def _poll_events(self):
        try:
            while True:
                ev = self.events.get_nowait()
                kind = ev[0]
                if kind == "connected":
                    self._build_chat()
                elif kind == "connect_failed":
                    self.login_msg.config(text=f"connection failed: {ev[1]}")
                elif kind == "msg":
                    self.add_message(ev[1], ev[2], is_self=False)
                elif kind == "status":
                    print("[status]", ev[1])     # console only, not in chat
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)


def main():
    root = tk.Tk()
    gui = ChatGUI(root)

    def on_close():
        if gui.client:
            gui.client.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()