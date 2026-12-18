import unittest
from presslens.engine import compute
class GuardTests(unittest.TestCase):
 def test_holdout(self):
  with self.assertRaises(ValueError): compute('.',1996435,'historical',[0])
 def test_channel(self):
  with self.assertRaises(ValueError): compute('.',1953632,'other',[0])
 def test_indices(self):
  for x in ([],[-1],[1,1],[True],list(range(257))):
   with self.assertRaises(ValueError): compute('.',1953632,'historical',x)
