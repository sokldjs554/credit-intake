import random
from copy import deepcopy
from unittest import TestCase

from data.pairs import check_split, count_pairs, make_pairs
from tools.checks import example


class PairTest(TestCase):
    def test_bad_pos(self):
        for pos in [True, 1.0, '1', None, -1, 0]:
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                make_pairs([dict(pos=pos, key='page', doc='a', kind='tax')])

    def test_split(self):
        self.assertIsNone(check_split([], []))
        self.assertIsNone(check_split(['a'], []))
        with self.assertRaises(ValueError):
            check_split(['b','b','a'], ['c','b','b'])

    def test_shuffled(self):
        rng = random.Random(14)
        for _ in range(500):
            docs = [(str(i),rng.choice('abc'),rng.randint(1,5)) for i in range(rng.randint(1,9))]
            pages = example(docs)
            keys = [p['key'] for p in pages]
            starts, length = {}, 0
            for i, (_, kind, n) in enumerate(docs):
                if i:
                    starts[length] = 'same_type' if docs[i-1][1] == kind else 'cross_type'
                length += n
            rng.shuffle(pages)
            before = deepcopy(pages)
            result = make_pairs(pages)
            self.assertEqual(pages, before)
            self.assertEqual(result, [(keys[i-1], keys[i], int(i in starts), starts.get(i, 'continue'))
                                      for i in range(1, length)])
            self.assertEqual(count_pairs(result * 3), {pair[:2]:3 for pair in result})
