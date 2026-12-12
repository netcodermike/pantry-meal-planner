import unittest,tempfile,json
from pathlib import Path
from planner import DEFAULT_RECIPES, export_shopping, rank_entries, rank_recipes, save, validate
class PlannerTests(unittest.TestCase):
    def test_ranking_and_missing(self):
        results=rank_recipes([' PASTA ','tomato','olive oil'],DEFAULT_RECIPES)
        self.assertEqual(results[0][:2],('Tomato pasta',[]))
        self.assertEqual(next(r[1] for r in results if r[0]=='Chickpea salad'),['chickpea','cucumber'])
    def test_persistence_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'pantry.json';data={'pantry':['egg'],'recipes':DEFAULT_RECIPES};save(path,data)
            self.assertEqual(validate(json.loads(path.read_text())),data)
        with self.assertRaises(ValueError):validate({'pantry':[],'recipes':[{'name':'x','ingredients':[]}]})

    def test_ranked_entries_retain_duplicate_recipe_identity(self):
        recipes = [
            {'name': 'Snack', 'ingredients': ['apple']},
            {'name': 'Snack', 'ingredients': ['beans']},
        ]
        ranked = rank_entries([' BEANS '], recipes)
        self.assertEqual([entry[3] for entry in ranked], [1, 0])
        self.assertEqual(ranked[0][1], [])

    def test_shopping_export_cannot_write_over_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / 'pantry.json'
            store.write_text('original')
            with self.assertRaisesRegex(ValueError, 'different file'):
                export_shopping(store, store, ['cucumber'])
            self.assertEqual(store.read_text(), 'original')
            shopping = store.with_name('shopping.txt')
            export_shopping(shopping, store, ['cucumber', 'onion'])
            self.assertEqual(shopping.read_text(encoding='utf-8'), 'cucumber\nonion\n')

if __name__=='__main__':unittest.main()
