"""Offline pantry inventory and recipe matching, with a Tkinter interface."""
import json
from pathlib import Path
import tempfile
import os

DEFAULT_RECIPES = [
    {'name': 'Tomato pasta', 'ingredients': ['pasta', 'tomato', 'olive oil']},
    {'name': 'Bean rice bowl', 'ingredients': ['rice', 'beans', 'onion']},
    {'name': 'Garden omelette', 'ingredients': ['egg', 'spinach', 'cheese']},
    {'name': 'Apple oats', 'ingredients': ['oats', 'apple', 'milk']},
    {'name': 'Chickpea salad', 'ingredients': ['chickpea', 'tomato', 'cucumber']},
]

def normalize(value):
    return value.strip().casefold()

def rank_entries(pantry, recipes):
    available = {normalize(x) for x in pantry}
    ranked = []
    for index, recipe in enumerate(recipes):
        ingredients = {normalize(x) for x in recipe['ingredients']}
        missing = sorted(ingredients - available)
        ranked.append((recipe['name'], missing, len(ingredients & available), index))
    return sorted(ranked, key=lambda row: (len(row[1]), -row[2], row[0]))


def rank_recipes(pantry, recipes):
    return [entry[:3] for entry in rank_entries(pantry, recipes)]

def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get('pantry'), list) or not isinstance(data.get('recipes'), list):
        raise ValueError('Expected pantry and recipes lists')
    if not all(isinstance(x, str) and normalize(x) for x in data['pantry']):
        raise ValueError('Pantry entries must be nonempty text')
    for r in data['recipes']:
        if not isinstance(r, dict) or not isinstance(r.get('name'), str) or not r['name'].strip() or not isinstance(r.get('ingredients'), list) or not r['ingredients'] or not all(isinstance(i, str) and normalize(i) for i in r['ingredients']):
            raise ValueError('Each recipe needs a name and a nonempty ingredients list')
    return data

def save(path, data):
    validate(data)
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def export_shopping(destination, store, items):
    destination, store = Path(destination), Path(store)
    if (destination.resolve() == store.resolve()
            or (destination.exists() and store.exists() and destination.samefile(store))):
        raise ValueError('Choose a different file from the pantry store')
    destination.write_text('\n'.join(items) + '\n', encoding='utf-8')


def launch(path):
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
    path = Path(path)
    data = validate(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else {'pantry': [], 'recipes': DEFAULT_RECIPES}
    root = tk.Tk(); root.title('Pantry Meal Planner'); root.geometry('860x600')
    main = ttk.Frame(root, padding=20); main.pack(fill='both', expand=True)
    ttk.Label(main, text='What can you cook?', font=('Segoe UI', 24)).pack(anchor='w')
    ttk.Label(main, text='Add ingredients you have. Select meals to collect a shopping list.').pack(anchor='w', pady=10)
    row = ttk.Frame(main); row.pack(fill='x')
    ingredient = ttk.Entry(row); ingredient.pack(side='left', fill='x', expand=True)
    pantry_list = tk.Listbox(main, height=5); pantry_list.pack(fill='x', pady=10)
    ready_only = tk.BooleanVar(root)
    ttk.Checkbutton(main, text='Ready to cook only', variable=ready_only,
                    command=lambda: refresh()).pack(anchor='w', pady=(0, 6))
    meals = tk.Listbox(main, selectmode='extended', exportselection=False); meals.pack(fill='both', expand=True)
    ranked = []

    def refresh():
        nonlocal ranked
        selected = {ranked[index][3] for index in meals.curselection()}
        pantry_list.delete(0, 'end')
        for item in sorted(data['pantry']):
            pantry_list.insert('end', item)
        entries = rank_entries(data['pantry'], data['recipes'])
        ranked = [entry for entry in entries if not entry[1]] if ready_only.get() else entries
        meals.delete(0, 'end')
        for index, (name, missing, _, recipe_index) in enumerate(ranked):
            meals.insert('end', f'{name} — ' + ('ready to cook' if not missing else 'need: ' + ', '.join(missing)))
            if recipe_index in selected:
                meals.selection_set(index)

    def persist(updated):
        nonlocal data
        try:
            save(path, updated)
        except (OSError, ValueError) as error:
            messagebox.showerror('Save failed', str(error))
            return False
        data = updated
        refresh()
        return True

    def add():
        value = normalize(ingredient.get())
        if not value:
            return
        if value in {normalize(item) for item in data['pantry']} or persist({**data, 'pantry': [*data['pantry'], value]}):
            ingredient.delete(0, 'end')

    def remove():
        selected = {pantry_list.get(i) for i in pantry_list.curselection()}
        if selected:
            persist({**data, 'pantry': [item for item in data['pantry'] if item not in selected]})

    def recipe():
        name = simpledialog.askstring('New recipe', 'Recipe name:', parent=root)
        if not name or not name.strip(): return
        raw = simpledialog.askstring('Ingredients', 'Comma-separated ingredients:', parent=root)
        if not raw: return
        values = sorted({normalize(x) for x in raw.split(',') if normalize(x)})
        if values:
            new_recipe = {'name': name.strip(), 'ingredients': values}
            persist({**data, 'recipes': [*data['recipes'], new_recipe]})

    def shopping():
        selected = meals.curselection()
        if not selected:
            messagebox.showinfo('Choose meals', 'Select one or more meals first.')
            return
        items = sorted({item for i in selected for item in ranked[i][1]})
        if not items:
            messagebox.showinfo('Shopping list', 'You already have everything for these meals.')
            return
        destination = filedialog.asksaveasfilename(defaultextension='.txt', filetypes=[('Text', '*.txt')])
        if destination:
            try:
                export_shopping(destination, path, items)
            except (OSError, ValueError) as error:
                messagebox.showerror('Export failed', str(error))
    ttk.Button(row, text='Add ingredient', command=add).pack(side='right')
    controls = ttk.Frame(main); controls.pack(fill='x', pady=12)
    for label, command in [('Remove selected ingredient', remove), ('Add recipe', recipe), ('Export shopping list', shopping)]:
        ttk.Button(controls, text=label, command=command).pack(side='left', padx=4)
    ingredient.bind('<Return>', lambda e: add()); refresh(); root.mainloop()

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', default='pantry.json'); args = parser.parse_args()
    try: launch(args.store)
    except (OSError, ValueError, json.JSONDecodeError) as e: parser.exit(1, f'Cannot open pantry: {e}\n')
