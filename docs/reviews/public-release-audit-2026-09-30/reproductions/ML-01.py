from pathlib import Path
from unittest.mock import patch
import tempfile
import numpy as np
import pandas as pd
import torch
from agenticcre.tools.grelu_tools import GReLUTools
class ToyModel:
    def __init__(self, fail=False):
        self.data_params={'tasks': {'name':['target','background']}, 'train': {'seq_len':4}}
        self.transform=None
        self.fail=fail
    def eval(self): return self
    def get_task_idxs(self,tasks, invert=False):
        if tasks is None: return [0,1]
        idx=[int(t) if isinstance(t,(int,np.integer)) else self.data_params['tasks']['name'].index(t) for t in tasks]
        return [i for i in (0,1) if i not in idx] if invert else idx
    def add_transform(self,t): self.transform=t
    def reset_transform(self): self.transform=None
    def raw(self,seqs):
        # Sequence AAAA is strict optimum; every mutation is lower.
        return np.asarray([[[1+s.count('A')],[1.]] for s in seqs],dtype=np.float32)
    def predict_on_seqs(self,seqs,device='cpu'):
        y=self.raw(seqs)
        return self.transform.compute(y) if self.transform is not None else y
    def predict_on_dataset(self,dataset,**kwargs):
        if self.fail: raise RuntimeError('simulated out of memory during evolve')
        from grelu.sequence.format import convert_input_type
        seqs=convert_input_type(torch.stack([dataset[i] for i in range(len(dataset))]),'strings')
        return self.predict_on_seqs(seqs)

def tools_for(model=None):
    t=GReLUTools(device='cpu')
    t._model=model or ToyModel()
    t._tasks_df=pd.DataFrame(t._model.data_params['tasks'])
    t.config['seq_len']=4
    return t

def capture(**kwargs):
    scores = kwargs['prediction_transform'].compute(np.array([[[10.],[8.]],[[2.],[0.5]]], dtype=np.float32))
    print('actual',scores.ravel())  # [2,1.5], selects first
    print('documented',np.log([10,2])-np.log([8,0.5]))  # [.223,1.386], selects second
    return pd.DataFrame([{'iter':0,'seq':'AAAA','prediction_score':4.}])
with tempfile.TemporaryDirectory() as d, patch('grelu.design.evolve',side_effect=capture):
    tools_for().optimize_sequence([0],start_sequence='AAAA',max_iterations=0,output_csv=d+'/trajectory.csv',verbose=False)

