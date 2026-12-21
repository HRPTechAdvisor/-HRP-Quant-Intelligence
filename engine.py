import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

def features(bars):
    p=pd.Series([float(b['c']) for b in bars])
    if len(p)<150 or not np.isfinite(p).all() or (p<=0).any():
        raise ValueError('At least 150 valid positive daily closes required')
    r=p.pct_change()
    x=pd.DataFrame({'r1':r,'r5':p.pct_change(5),'r20':p.pct_change(20),'vol':r.rolling(20).std(),'trend':p/p.rolling(20).mean()-1})
    return p,x

def analyze(bars):
    p,x=features(bars)
    y=(p.shift(-1)>p).astype(int)
    X=x.iloc[20:-1]; Y=y.iloc[20:-1]
    cut=int(len(X)*.7)
    def model(): return RandomForestClassifier(n_estimators=150,max_depth=4,min_samples_leaf=8,random_state=42,n_jobs=1)
    if Y.iloc[:cut].nunique()<2: raise ValueError('Training data needs both classes')
    m=model().fit(X.iloc[:cut],Y.iloc[:cut])
    pred=m.predict_proba(X.iloc[cut:])[:,list(m.classes_).index(1)]
    ret=p.pct_change().shift(-1).loc[X.iloc[cut:].index].to_numpy()
    pos=(pred>.60).astype(float)
    changes=np.abs(np.diff(np.r_[0,pos]))
    equity=np.cumprod(1+pos*ret-.001*changes)
    peak=np.maximum.accumulate(np.r_[1,equity])[1:]
    m=model().fit(X,Y)
    prob=float(m.predict_proba(x.iloc[[-1]])[0,list(m.classes_).index(1)])
    return {'probability_up':prob,'holdout_accuracy':float(np.mean((pred>=.5)==Y.iloc[cut:].to_numpy())),'holdout_return':float(equity[-1]-1),'benchmark_return':float(np.prod(1+ret)-1),'max_drawdown':float(np.max(1-equity/peak)),'holdout_days':len(ret),'signal':'LONG' if prob>.60 else 'CASH','warning':'Uncalibrated model probability; historical results not predictive of profits. Close-to-close simulation may overstate executable returns.'}
