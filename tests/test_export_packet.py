import unittest
from unittest.mock import Mock
import numpy as np
import torch
from serving.export_packet import PacketBoundary,ort_logits

class PacketTest(unittest.TestCase):
    def test_single_and_invalid_bypass(self):
        session=Mock()
        pages=np.zeros((21,3,2,2),dtype=np.float32)
        hints=np.zeros((20,5),dtype=np.float32)
        out=ort_logits(session,pages[:1],hints[:0])
        self.assertEqual((out.shape,out.dtype),((0,),np.float32))
        for p,h in [(pages,hints),(pages[:0],hints[:0]),(pages[:3],hints[:1]),(pages[:2],hints[:1,:4])]:
            with self.assertRaises(ValueError):
                ort_logits(session,p,h)
        session.run.assert_not_called()

    def test_adjacent_order_and_shape(self):
        encoder=Mock(side_effect=lambda p:p)
        def fuse(left,right,hints,mode):
            self.assertEqual(mode,'hybrid')
            return right-left+hints[:,:1]
        model=PacketBoundary(encoder,torch.nn.Identity(),fuse)
        x=torch.tensor([[1.],[4.],[3.],[8.]])
        h=torch.zeros((3,5))
        h[1,0]=2.
        self.assertEqual(model(x,h).tolist(),[3.,1.,5.])
        encoder.assert_called_once_with(x)
        self.assertEqual(model(x[:2],h[:1]).shape,(1,))
