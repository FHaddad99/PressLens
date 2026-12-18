import unittest
import numpy as np
from presslens.expected import predict
class ExpectedTests(unittest.TestCase):
    def test_conservation_and_zero(self):
        model={'n':1,'coef':[[0.]],'roles':['CB'],'team_coef':[55.]}
        p,t=predict(np.ones((2,1)),np.zeros((2,11),dtype=int),model)
        np.testing.assert_allclose(p,5); np.testing.assert_allclose(t,55)
    def test_invalid(self):
        model={'n':1,'coef':[[1.]],'roles':['CB'],'team_coef':[55.]}
        with self.assertRaises(ValueError): predict(np.ones((1,1)),np.ones((1,11),dtype=int),model)
        with self.assertRaises(ValueError): predict(np.array([[np.nan]]),np.zeros((1,11),dtype=int),model)
    def test_bounds(self):
        model={'n':1,'coef':[[1.]],'roles':['CB'],'team_coef':[120.]}
        p,t=predict(np.ones((1,1)),np.zeros((1,11),dtype=int),model)
        np.testing.assert_allclose(p.sum(1),100); np.testing.assert_allclose(t,100)
