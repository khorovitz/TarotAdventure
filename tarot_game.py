import tkinter as tk
from PIL import Image, ImageOps, ImageTk
import os
import random
import re
import threading
from queue import Empty, Queue
from cardmeanings import CARD_MEANINGS
from infinite_story.infinite_story import generate_tarot_scene, load_story

directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cardimgs")
CARD_WIDTH = 140
CARD_HEIGHT = 210


def load_images(directory):
    images = {}
    for filename in os.listdir(directory):
        if filename.endswith(".png"):
            image_path = os.path.join(directory, filename)
            image = Image.open(image_path)
            image = image.resize((CARD_WIDTH, CARD_HEIGHT), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image)
            images[filename] = photo
    return images


def format_card_name(filename):
    name = os.path.splitext(filename)[0]
    if "-" in name:
        _, name = name.split("-", 1)
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)

    match = re.fullmatch(r"(Wands|Cups|Swords|Pentacles)(\d{2})", name)
    if match:
        suit, rank_text = match.groups()
        rank = int(rank_text)
        rank_names = {
            1: "Ace",
            11: "Page",
            12: "Knight",
            13: "Queen",
            14: "King",
        }
        rank_name = rank_names.get(rank, str(rank))
        return f"{rank_name} of {suit}"

    return name.replace("_", " ")


class TarotGame:
    def __init__(self, root):
        self.root = root
        self.root.title("Tarot Adventure")
        self.root.geometry("960x680")
        self.root.minsize(820, 600)
        self.root.configure(bg="#17152d")
        background_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "assets",
            "tarot_background.png",
        )
        self.background_source = Image.open(background_path).convert("RGB")
        self.add_window_background(self.root)

        self.images = load_images(directory)
        if not self.images:
            raise RuntimeError("No tarot card images were found.")

        back_candidates = [name for name in self.images if "back" in name.lower()]
        self.card_back = self.images[back_candidates[0]] if back_candidates else next(iter(self.images.values()))

        draw_candidates = [name for name in self.images if "back" not in name.lower()]
        self.card_names = draw_candidates
        missing_meanings = [
            os.path.splitext(name)[0]
            for name in self.card_names
            if os.path.splitext(name)[0] not in CARD_MEANINGS
        ]
        if missing_meanings:
            raise RuntimeError(
                "Missing meanings for card images: " + ", ".join(missing_meanings)
            )

        self.current_cards = []
        self.current_reversed = []
        self.revealed_cards = set()
        self.card_buttons = []
        self.card_labels = []
        self.story_active = False
        self.story_data = None
        self.story_scene_key = "start"
        self.story_history = []
        self.story_actions = []
        self.pending_story_choice = None
        self.card_drawn_for_action = False
        self.story_window = None
        self.story_text_widget = None
        self.story_status_label = None
        self.story_choices_frame = None
        self.story_action_buttons = []
        self.next_turn_button = None
        self.story_generation_in_progress = False
        self.story_turn_complete = False
        self.story_request_token = None

        self.build_interface()

    def add_window_background(self, window):
        background_label = tk.Label(window, bd=0, highlightthickness=0)
        background_label.place(x=0, y=0, relwidth=1, relheight=1)

        def resize_background(event):
            if event.widget is not window:
                return
            image = ImageOps.fit(
                self.background_source,
                (max(event.width, 1), max(event.height, 1)),
                method=Image.Resampling.LANCZOS,
            )
            photo = ImageTk.PhotoImage(image)
            background_label.config(image=photo)
            background_label.image = photo
            background_label.lower()

        window.bind("<Configure>", resize_background, add="+")

    def build_interface(self):
        title = tk.Label(
            self.root,
            text="YOUR TAROT ADVENTURE",
            font=("Georgia", 26, "bold"),
            fg="#f4dfb3",
            bg="#17152d",
        )
        title.pack(pady=(24, 6))

        subtitle = tk.Label(
            self.root,
            text="Start an adventure, then draw one card to decide each story choice",
            font=("Georgia", 13),
            fg="#d8c8f0",
            bg="#17152d",
        )
        subtitle.pack(pady=(0, 18))

        cards_frame = tk.Frame(self.root, bg="#17152d")
        cards_frame.pack(pady=10)

        column = tk.Frame(cards_frame, bg="#17152d", padx=20)
        column.grid(row=0, column=0)

        position_label = tk.Label(
            column,
            text="YOUR CARD",
            font=("Georgia", 12, "bold"),
            fg="#c9b2dd",
            bg="#17152d",
        )
        position_label.pack(pady=(0, 8))

        card_button = tk.Button(
            column,
            image=self.card_back,
            bd=3,
            relief="solid",
            bg="#2b2550",
            activebackground="#3b3467",
            command=lambda: self.reveal_card(0),
        )
        card_button.pack()

        name_label = tk.Label(
            column,
            text="",
            font=("Georgia", 11),
            fg="#f4dfb3",
            bg="#17152d",
            wraplength=CARD_WIDTH,
            height=2,
        )
        name_label.pack(pady=(8, 0))

        self.card_buttons.append(card_button)
        self.card_labels.append(name_label)

        self.status_label = tk.Label(
            self.root,
            text="Start an adventure to begin.",
            font=("Georgia", 13),
            fg="#ffffff",
            bg="#17152d",
            wraplength=760,
            justify="center",
        )
        self.status_label.pack(pady=(18, 12))

        meaning_title = tk.Label(
            self.root,
            text="CARD GUIDANCE",
            font=("Georgia", 11, "bold"),
            fg="#e8c985",
            bg="#17152d",
        )
        meaning_title.pack(pady=(2, 6))

        meaning_frame = tk.Frame(self.root, bg="#17152d")
        meaning_frame.pack(fill="both", expand=True, padx=70, pady=(0, 8))

        self.meaning_text = tk.Text(
            meaning_frame,
            height=5,
            wrap="word",
            font=("Georgia", 11),
            fg="#f4dfb3",
            bg="#24213e",
            relief="flat",
            padx=12,
            pady=8,
            state="disabled",
        )
        self.meaning_text.pack(side="left", fill="both", expand=True)

        meaning_scrollbar = tk.Scrollbar(
            meaning_frame,
            command=self.meaning_text.yview,
        )
        meaning_scrollbar.pack(side="right", fill="y")
        self.meaning_text.config(yscrollcommand=meaning_scrollbar.set)

        button_frame = tk.Frame(self.root, bg="#17152d")
        button_frame.pack(pady=8)

        self.draw_button = tk.Button(
            button_frame,
            text="Draw One Card",
            command=self.draw_cards,
            font=("Georgia", 12, "bold"),
            fg="#17152d",
            bg="#e8c985",
            activebackground="#f4dfb3",
            padx=18,
            pady=8,
            relief="raised",
            state="disabled",
        )
        self.draw_button.grid(row=0, column=0, padx=8)

        tk.Button(
            button_frame,
            text="New Adventure",
            command=self.reset_reading,
            font=("Georgia", 12, "bold"),
            fg="#17152d",
            bg="#c9b2dd",
            activebackground="#dcccf0",
            padx=18,
            pady=8,
            relief="raised",
        ).grid(row=0, column=1, padx=8)

        self.story_button = tk.Button(
            button_frame,
            text="Start Story",
            command=self.start_story,
            font=("Georgia", 12, "bold"),
            fg="#17152d",
            bg="#b8d8c0",
            activebackground="#d1ead7",
            padx=18,
            pady=8,
            relief="raised",
            state="normal",
        )
        self.story_button.grid(row=0, column=2, padx=8)

    def draw_cards(self):
        if not self.card_names:
            self.status_label.config(text="No tarot cards are available.")
            return

        self.current_cards = random.sample(self.card_names, 1)
        self.current_reversed = [random.choice((False, True))]
        self.revealed_cards.clear()
        self.story_button.config(state="disabled" if self.story_active else "normal")
        if self.story_active:
            self.draw_button.config(state="disabled")
            self.next_turn_button.config(state="disabled")
        for index, card_name in enumerate(self.current_cards):
            self.card_buttons[index].config(
                image=self.card_back,
                state="normal",
            )
            self.card_labels[index].config(text="")
        self.set_meaning_text("")
        self.status_label.config(
            text="Your card is ready. Click it to reveal and make your story choice."
        )

    def reveal_card(self, index):
        if not self.current_cards:
            self.status_label.config(text="Draw one card before revealing it.")
            return
        if index in self.revealed_cards:
            if self.story_active:
                self.choose_story_card(index)
            return

        card_name = self.current_cards[index]
        card_title = format_card_name(card_name)
        is_reversed = self.current_reversed[index]
        orientation = "Reversed" if is_reversed else "Upright"
        card_label = f"{card_title}\n({orientation})"
        self.card_buttons[index].config(image=self.images[card_name])
        self.card_labels[index].config(text=card_label)

        self.revealed_cards.add(index)
        self.update_meanings()
        if self.story_active:
            if self.pending_story_choice and self.card_drawn_for_action:
                self.choose_story_card(index)
        else:
            self.story_button.config(state="normal")
        position = "Your card"
        self.status_label.config(
            text=f"{position}: {card_title} — {orientation.lower()} meaning shown below."
        )

    def update_meanings(self):
        sections = []
        for index in sorted(self.revealed_cards):
            card_name = self.current_cards[index]
            card_id = os.path.splitext(card_name)[0]
            meaning = CARD_MEANINGS[card_id]
            orientation = "reversed" if self.current_reversed[index] else "upright"
            title = format_card_name(card_name)
            sections.append(
                f"{title} ({orientation.title()})\n"
                f"Keywords: {meaning['keywords']}\n"
                f"{meaning[orientation]}"
            )
        self.set_meaning_text("\n\n".join(sections))

    def start_story(self):
        if self.story_active:
            return
        self.story_data = load_story()
        self.story_scene_key = "start"
        self.story_history = []
        self.story_actions = []
        self.pending_story_choice = None
        self.card_drawn_for_action = False
        self.story_active = True
        self.story_generation_in_progress = False
        self.story_turn_complete = False
        self.story_request_token = None
        self.story_button.config(state="disabled")
        self.draw_button.config(state="disabled")
        self.next_turn_button = None
        self.current_cards = []
        self.current_reversed = []
        self.revealed_cards.clear()
        for button, label in zip(self.card_buttons, self.card_labels):
            button.config(image=self.card_back)
            label.config(text="")
        self.set_meaning_text("")

        self.story_window = tk.Toplevel(self.root)
        self.story_window.title("Your Tarot Adventure")
        self.story_window.geometry("760x610")
        self.story_window.configure(bg="#17152d")
        self.add_window_background(self.story_window)
        self.story_window.protocol("WM_DELETE_WINDOW", self.close_story)

        tk.Label(
            self.story_window,
            text="YOUR TAROT ADVENTURE",
            font=("Georgia", 19, "bold"),
            fg="#f4dfb3",
            bg="#17152d",
        ).pack(pady=(18, 8))

        self.story_status_label = tk.Label(
            self.story_window,
            text="Choose a story action. Then draw one card to determine what happens.",
            font=("Georgia", 10),
            fg="#d8c8f0",
            bg="#17152d",
            wraplength=700,
            justify="center",
        )
        self.story_status_label.pack(fill="x", padx=24, pady=(0, 8))

        story_frame = tk.Frame(self.story_window, bg="#17152d")
        story_frame.pack(fill="both", expand=True, padx=24, pady=8)
        self.story_text_widget = tk.Text(
            story_frame,
            height=16,
            wrap="word",
            font=("Georgia", 12),
            fg="#f4dfb3",
            bg="#24213e",
            relief="flat",
            padx=14,
            pady=12,
            state="disabled",
        )
        self.story_text_widget.pack(side="left", fill="both", expand=True)
        story_scrollbar = tk.Scrollbar(
            story_frame,
            command=self.story_text_widget.yview,
        )
        story_scrollbar.pack(side="right", fill="y")
        self.story_text_widget.config(yscrollcommand=story_scrollbar.set)

        self.story_choices_frame = tk.Frame(self.story_window, bg="#17152d")
        self.story_choices_frame.pack(fill="x", padx=24, pady=(4, 8))

        self.next_turn_button = tk.Button(
            self.story_window,
            text="Draw One Card for This Choice",
            command=self.draw_card_for_choice,
            state="disabled",
            font=("Georgia", 11, "bold"),
            padx=14,
            pady=7,
        )
        self.next_turn_button.pack(pady=(0, 14))

        self.story_window.bind("<Return>", lambda event: self.draw_card_for_choice())
        self.story_window.bind("<space>", lambda event: self.draw_card_for_choice())
        for key in range(1, 10):
            self.story_window.bind(
                f"<KeyPress-{key}>",
                lambda event, index=key - 1: self.select_story_action(index),
            )
        self.append_story_text(self.story_data["scenes"]["start"]["text"])
        self.update_story_choices()

    def update_story_choices(self):
        for child in self.story_choices_frame.winfo_children():
            child.destroy()
        self.story_action_buttons = []
        scene = self.story_data["scenes"].get(self.story_scene_key, {})
        self.story_actions = scene.get("choices", [])
        if not self.story_actions:
            self.story_actions = [
                {"text": "Explore the new surroundings", "scene_key": None},
                {"text": "Follow a new clue", "scene_key": None},
                {"text": "Pause and reflect on the card", "scene_key": None},
            ]

        for index, action in enumerate(self.story_actions):
            action_button = tk.Button(
                self.story_choices_frame,
                text=f"{index + 1}. {action['text']}",
                command=lambda choice=index: self.select_story_action(choice),
                font=("Georgia", 10, "bold"),
                padx=10,
                pady=7,
                wraplength=215,
            )
            action_button.pack(side="left", fill="x", expand=True, padx=5)
            self.story_action_buttons.append(action_button)

    def select_story_action(self, index):
        if (
            not self.story_active
            or self.story_generation_in_progress
            or self.card_drawn_for_action
            or index < 0
            or index >= len(self.story_actions)
        ):
            return

        self.pending_story_choice = self.story_actions[index]
        self.story_turn_complete = False
        self.card_drawn_for_action = False
        self.next_turn_button.config(state="normal")
        self.story_status_label.config(
            text=(
                f"Chosen: {self.pending_story_choice['text']}. "
                "Draw one card for this choice."
            )
        )
        for button in self.story_action_buttons:
            button.config(state="disabled")

    def append_story_text(self, text):
        self.story_text_widget.config(state="normal")
        self.story_text_widget.insert("end", f"\n\n{text}")
        self.story_text_widget.see("end")
        self.story_text_widget.config(state="disabled")

    def choose_story_card(self, index):
        if (
            not self.story_active
            or self.story_generation_in_progress
            or self.story_turn_complete
            or not self.pending_story_choice
            or not self.card_drawn_for_action
            or index not in self.revealed_cards
            or not self.story_window
            or not self.story_window.winfo_exists()
        ):
            return

        card_name = self.current_cards[index]
        card_id = os.path.splitext(card_name)[0]
        orientation = "reversed" if self.current_reversed[index] else "upright"
        action = self.pending_story_choice
        target_key = action.get("scene_key")
        destination_scene = self.story_data["scenes"].get(target_key, {})
        card = {
            "position": "Decision",
            "title": format_card_name(card_name),
            "orientation": orientation,
            "meaning": CARD_MEANINGS[card_id][orientation],
        }
        self.story_generation_in_progress = True
        request_token = object()
        self.story_request_token = request_token
        self.next_turn_button.config(state="disabled")
        self.story_status_label.config(
            text=(
                f"Gemini is writing the result of your choice and "
                f"{card['title']} (up to 15 seconds)."
            )
        )
        context = "\n\n".join(
            [
                self.story_data["scenes"]["start"]["text"],
                *self.story_history[-3:],
            ]
        )
        result_queue = Queue(maxsize=1)

        def request_scene():
            try:
                scene_text = generate_tarot_scene(
                    card,
                    context,
                    action["text"],
                    destination_scene.get("text", ""),
                )
            except Exception as error:
                result_queue.put((None, str(error)))
            else:
                result_queue.put((scene_text, None))

        threading.Thread(target=request_scene, daemon=True).start()
        self.root.after(
            100,
            self.poll_story_result,
            card,
            action,
            result_queue,
            request_token,
        )

    def poll_story_result(self, card, action, result_queue, request_token):
        if (
            not self.story_active
            or not self.story_window
            or not self.story_window.winfo_exists()
            or self.story_request_token is not request_token
        ):
            return
        try:
            scene, error = result_queue.get_nowait()
        except Empty:
            self.root.after(
                100,
                self.poll_story_result,
                card,
                action,
                result_queue,
                request_token,
            )
            return
        self.finish_story_turn(card, action, scene=scene, error=error)

    def finish_story_turn(self, card, action, scene=None, error=None):
        if not self.story_window or not self.story_window.winfo_exists():
            return
        self.story_generation_in_progress = False
        self.story_turn_complete = True
        turn_heading = (
            f"Turn {len(self.story_history) + 1}: {action['text']}\n"
            f"Card: {card['title']} ({card['orientation']})"
        )
        if error:
            scene = self.offline_story_turn(card, action)
            self.story_status_label.config(
                text=f"Gemini unavailable; continuing with the offline story. {error}"
            )
        else:
            target_key = action.get("scene_key")
            self.story_scene_key = (
                target_key if target_key in self.story_data["scenes"] else None
            )
            self.story_status_label.config(
                text="Choose your next story action."
            )

        turn_text = f"{turn_heading}\n{card['meaning']}\n\n{scene}"
        self.story_history.append(turn_text)
        self.append_story_text(turn_text)
        self.pending_story_choice = None
        self.card_drawn_for_action = False
        self.next_turn_button.config(state="disabled")
        self.update_story_choices()

    def offline_story_turn(self, card, action):
        target_key = action.get("scene_key")
        next_scene = self.story_data["scenes"].get(target_key)
        self.story_scene_key = target_key if next_scene else None
        if next_scene:
            destination = next_scene["text"]
        else:
            destination = (
                "The path leads beyond the saved scenes, where a new possibility "
                "begins to take shape."
            )
        return (
            f"You choose to {action['text'].lower()}. "
            f"{card['title']} offers this guidance: {card['meaning']}\n\n"
            f"{destination}"
        )

    def draw_card_for_choice(self):
        if (
            not self.story_active
            or self.story_generation_in_progress
            or not self.pending_story_choice
            or self.card_drawn_for_action
        ):
            return
        self.card_drawn_for_action = True
        self.draw_cards()
        self.story_status_label.config(
            text="Click the card in the main window to reveal the outcome."
        )

    def close_story(self):
        self.story_active = False
        self.story_generation_in_progress = False
        self.story_turn_complete = False
        self.story_request_token = None
        self.story_window.destroy()
        self.story_window = None
        self.story_text_widget = None
        self.story_status_label = None
        self.story_choices_frame = None
        self.story_action_buttons = []
        self.next_turn_button = None
        self.story_actions = []
        self.pending_story_choice = None
        self.card_drawn_for_action = False
        self.draw_button.config(state="normal")
        self.story_button.config(state="normal")

    def set_meaning_text(self, text):
        self.meaning_text.config(state="normal")
        self.meaning_text.delete("1.0", "end")
        self.meaning_text.insert("1.0", text)
        self.meaning_text.config(state="disabled")

    def reset_reading(self):
        if self.story_window and self.story_window.winfo_exists():
            self.close_story()
        self.current_cards = []
        self.current_reversed = []
        self.revealed_cards.clear()
        self.story_active = False
        self.story_data = None
        self.story_scene_key = "start"
        self.story_history = []
        self.story_actions = []
        self.pending_story_choice = None
        self.card_drawn_for_action = False
        self.story_generation_in_progress = False
        self.story_turn_complete = False
        self.story_request_token = None
        self.story_button.config(state="normal")
        self.draw_button.config(state="disabled")
        for button, label in zip(self.card_buttons, self.card_labels):
            button.config(image=self.card_back, state="normal")
            label.config(text="")
        self.set_meaning_text("")
        self.status_label.config(text="Start an adventure to begin.")


def main():
    window = tk.Tk()
    TarotGame(window)
    window.mainloop()

if __name__ == "__main__":
    main()