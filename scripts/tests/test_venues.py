from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import city_layers
import social


class VenueTests(unittest.TestCase):
    def test_multiple_tags_count_once(self):
        rows = [(13,52,'n',{'amenity':'doctors','healthcare':'doctor'}),
                (14,52,'n',{'healthcare':'physiotherapist'}),
                (15,52,'n',{'amenity':'parking','shop':'deli'})]
        self.assertEqual([x[2] for x in city_layers.venues(rows)],
                         ['Healthcare','Healthcare','Groceries'])

    def test_restricted_and_closed(self):
        for tags in [{'access':'private'}, {'access':'no'}, {'disused':'yes'},
                     {'opening_hours':'closed'}, {'construction':'yes'}]:
            self.assertIsNone(city_layers.classify(dict(tags,leisure='swimming_pool')))

    def test_duplicate_node_and_area(self):
        cafe={'name':'Test Café','amenity':'cafe','addr:housenumber':'10'}
        rows=[(13,52,'n',cafe),(13.0001,52,'r',dict(cafe,name='TEST  CAFÉ')),
              (13.0001,52,'w',{**cafe,'addr:housenumber':'12'}),
              (13.002,52,'n',cafe)]
        self.assertEqual(len(list(city_layers.venues(rows))),3)

    def test_all_layers_explain_totals(self):
        for path in (social.ROOT/'data/layers').glob('*.json'):
            rows=social.read(path)
            self.assertEqual([r['title'] for r in rows],list(city_layers.GROUPS))
            for row in rows:
                self.assertEqual(sum(row['breakdown'].values()),row['count'],path.name)
                self.assertEqual(len(row['points']),row['count'],path.name)
