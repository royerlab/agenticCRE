import numpy as np,pandas as pd
from agenticcre.oracles._decima_worker import summarise
try:
    print(summarise(np.array([1.,2.]),pd.DataFrame({'cell_type':['a','b']}),[0,1]))
except Exception as e:
    print(type(e).__name__,str(e))
# ValueError: zero-size array to reduction operation minimum which has no identity

