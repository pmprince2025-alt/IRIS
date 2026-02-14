import tkinter as tk
from tkinterweb import HtmlFrame

root = tk.Tk()
frame = HtmlFrame(root)
frame.load_file("c:/Users/user/Desktop/nexus/index.html")
frame.pack(fill="both", expand=True)
root.mainloop()
