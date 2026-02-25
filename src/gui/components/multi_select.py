import customtkinter as ctk

class MultiSelect(ctk.CTkFrame):
    def __init__(self, master, label_text, items=None, suggested_items=None, **kwargs):
        super().__init__(master, **kwargs)
        self.items = items if items else []
        self.suggested_items = suggested_items if suggested_items else []
        self.configured_callback = None
        self.is_expanded = False

        # Header - acts like a dropdown button
        self.header_btn = ctk.CTkButton(self, text=f"{label_text}: 0 selected", 
                                        anchor="w", fg_color=("gray85", "gray25"),
                                        text_color=("black", "white"),
                                        hover_color=("gray75", "gray35"),
                                        font=(None, 13),
                                        command=self.toggle_expand)
        self.header_btn.pack(fill="x", padx=2, pady=2)

        # Expandable Content
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        # Initially hidden

        self.scroll_frame = ctk.CTkScrollableFrame(self.content_frame, height=150)
        self.scroll_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.input_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        self.input_frame.pack(fill="x", padx=5, pady=(0, 5))

        # We always create the suggestion menu but hide it if no suggestions
        self.suggestion_menu = ctk.CTkOptionMenu(self.input_frame, values=["Pick...", *self.suggested_items], 
                                                 command=self.add_suggested_item, width=80)
        if self.suggested_items:
            self.suggestion_menu.pack(side="left", padx=(0, 5))
            self.suggestion_menu.set("Pick...")
        
        self.entry = ctk.CTkEntry(self.input_frame, placeholder_text="Or write...")
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<KeyRelease>", self.on_entry_input)

        self.add_btn = ctk.CTkButton(self.input_frame, text="+", width=30, command=self.add_item)
        self.add_btn.pack(side="right", padx=(5, 0))

        # Correction/Suggestion Label (hidden by default)
        self.correction_label = ctk.CTkLabel(self.content_frame, text="", text_color="orange", font=(None, 10))
        # Not packed initially

        self.label_text_base = label_text
        self.render_items()

    def add_suggested_item(self, val):
        if val not in ["Pick...", "No match"] and val not in self.items:
            self.items.append(val)
            self.render_items()
            if self.configured_callback: self.configured_callback()
        self.suggestion_menu.set("Pick...")

    def on_entry_input(self, event):
        """Filters suggestion menu as you type in the entry field."""
        if not self.suggested_items: return
        
        val = self.entry.get().strip().lower()
        if not val:
            self.suggestion_menu.configure(values=["Pick...", *self.suggested_items])
            self.suggestion_menu.set("Pick...")
        else:
            # Filter suggestions by first letters
            filtered = [item for item in self.suggested_items if item.lower().startswith(val)]
            if filtered:
                self.suggestion_menu.configure(values=filtered)
                # If only one match, select it, otherwise show count
                if len(filtered) == 1:
                    self.suggestion_menu.set(filtered[0])
                else:
                    self.suggestion_menu.set(f"Matching ({len(filtered)})...")
            else:
                self.suggestion_menu.configure(values=["No match"])
                self.suggestion_menu.set("No match")

    def toggle_expand(self):
        if self.is_expanded:
            self.content_frame.pack_forget()
            self.is_expanded = False
        else:
            self.content_frame.pack(fill="both", expand=True)
            self.is_expanded = True

    def render_items(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        for item in self.items:
            item_frame = ctk.CTkFrame(self.scroll_frame, corner_radius=5)
            item_frame.pack(fill="x", pady=1, padx=2)
            
            lbl = ctk.CTkLabel(item_frame, text=item, font=(None, 11))
            lbl.pack(side="left", padx=5, pady=2)
            
            del_btn = ctk.CTkButton(item_frame, text="×", width=20, height=20, 
                                   fg_color="transparent", text_color=("gray10", "#DCE4EE"),
                                   hover_color="red", command=lambda x=item: self.remove_item(x))
            del_btn.pack(side="right", padx=2)
        
        self.update_header()

    def update_header(self):
        count = len(self.items)
        self.header_btn.configure(text=f"{self.label_text_base}: {count} selected")

    def add_item(self):
        val = self.entry.get().strip()
        if not val: return

        # City correction logic for "Cities" component
        if "Cities" in self.label_text_base:
            from data_utils import normalize_location
            suggested = normalize_location(val)
            # If correction happened, show suggestion label instead of adding immediately
            if suggested.lower() != val.lower() or suggested != val:
                self.show_city_correction(val, suggested)
                return

        self._finalize_add(val)

    def show_city_correction(self, original, suggested):
        self.correction_label.configure(text=f"Did you mean: {suggested}?")
        self.correction_label.pack(after=self.input_frame, fill="x", pady=(0, 5))
        
        # Override add button briefly or show confirm buttons?
        # Simpler: update entry and ask user to click + again
        self.entry.delete(0, "end")
        self.entry.insert(0, suggested)
        # Auto-hide after 3 seconds
        self.after(3000, self.correction_label.pack_forget)

    def _finalize_add(self, val):
        if val and val not in self.items:
            self.items.append(val)
            self.entry.delete(0, "end")
            self.render_items()
            if self.configured_callback: self.configured_callback()
            self.correction_label.pack_forget()

    def remove_item(self, item):
        if item in self.items:
            self.items.remove(item)
            self.render_items()
            if self.configured_callback: self.configured_callback()

    def get_selected(self):
        return self.items

    def set_items(self, items):
        self.items = list(items)
        self.render_items()

    def set_suggestions(self, suggested_items):
        self.suggested_items = suggested_items if suggested_items else []
        self.suggestion_menu.configure(values=["Pick...", *self.suggested_items])
        if self.suggested_items:
            self.suggestion_menu.pack(side="left", padx=(0, 5))
            self.suggestion_menu.set("Pick...")
        else:
            self.suggestion_menu.pack_forget()
